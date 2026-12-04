# Same infrastructure as deploy/provision.sh and deploy/deploy.sh, as Terraform.
# Applied by deploy/infra-manager.sh through Google Cloud Infrastructure Manager.
# Does NOT cover: building the image (gcloud builds submit), uploading the seed
# spreadsheet, or the billing budget. deploy/infra-manager.sh handles the first two.
#
# Resource names (skills-db, skills-catalog, skills-db-init, skills, skills-run,
# skills-database-url, <project>-data) match deploy/config.sh, which the script uses
# to build/push the image, upload the seed file and run the init job. Keep them in step.

locals {
  bucket_name        = "${var.project_id}-data"
  sql_connection     = google_sql_database_instance.db.connection_name
  invoker_members    = compact(split(",", var.invokers))
  service_account_id = "skills-run"
}

data "google_project" "this" {}

# ---------- APIs ----------
# Left enabled on destroy so `down` never breaks anything else in the project.
resource "google_project_service" "apis" {
  for_each = toset([
    "run.googleapis.com",
    "sqladmin.googleapis.com",
    "artifactregistry.googleapis.com",
    "secretmanager.googleapis.com",
    "cloudbuild.googleapis.com",
    "storage.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ])
  service            = each.value
  disable_on_destroy = false
}

# ---------- Artifact Registry (holds the image infra-manager.sh builds) ----------
resource "google_artifact_registry_repository" "skills" {
  repository_id = "skills"
  location      = var.region
  format        = "DOCKER"
  depends_on    = [google_project_service.apis]
}

# ---------- Service accounts and IAM ----------
# skills-run is the identity of both the Cloud Run service and the init job.
# Its bucket and secret access are granted next to those resources below.
resource "google_service_account" "run" {
  account_id   = local.service_account_id
  display_name = "Skills catalog Cloud Run"
  depends_on   = [google_project_service.apis]
}

resource "google_project_iam_member" "run_sql_client" {
  project = var.project_id
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.run.email}"
}

# New projects run Cloud Build as the default compute service account, which
# needs this role for `gcloud builds submit` to push to Artifact Registry.
resource "google_project_iam_member" "build_compute" {
  project = var.project_id
  role    = "roles/cloudbuild.builds.builder"
  member  = "serviceAccount:${data.google_project.this.number}-compute@developer.gserviceaccount.com"
}

# ---------- Storage bucket (seed file + import/export archive) ----------
resource "google_storage_bucket" "data" {
  name                        = local.bucket_name
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true # `down` deletes it even with archived files in it
  depends_on                  = [google_project_service.apis]
}

resource "google_storage_bucket_iam_member" "run_objects" {
  bucket = google_storage_bucket.data.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.run.email}"
}

# ---------- Cloud SQL (the main cost; pause.sh / resume.sh stop and start it) ----------
resource "google_sql_database_instance" "db" {
  name                = "skills-db"
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = var.deletion_protection

  settings {
    tier              = var.sql_tier
    edition           = "ENTERPRISE"
    availability_type = "ZONAL"
    disk_size         = 10
    disk_type         = "PD_SSD"
    disk_autoresize   = false

    backup_configuration {
      enabled    = true
      start_time = "08:00"
    }

    # Public IP but NO authorized networks: reachable only through Cloud Run's
    # built-in Cloud SQL connection.
    ip_configuration {
      ipv4_enabled = true
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_sql_database" "app" {
  name     = var.db_name
  instance = google_sql_database_instance.db.name
}

resource "random_password" "db" {
  length  = 48
  special = false # letters and digits only, safe inside a URL
}

resource "google_sql_user" "app" {
  name     = var.db_user
  instance = google_sql_database_instance.db.name
  password = random_password.db.result
}

# ---------- Secret: full DATABASE_URL ----------
# The app reads one DATABASE_URL; it connects over the Unix socket that Cloud Run
# mounts at /cloudsql. The password is also stored in Terraform state.
resource "google_secret_manager_secret" "database_url" {
  secret_id = "skills-database-url"
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_version" "database_url" {
  secret      = google_secret_manager_secret.database_url.id
  secret_data = "postgresql+psycopg://${var.db_user}:${random_password.db.result}@/${var.db_name}?host=/cloudsql/${local.sql_connection}"
}

resource "google_secret_manager_secret_iam_member" "run_reads" {
  secret_id = google_secret_manager_secret.database_url.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.run.email}"
}

# ---------- Cloud Run service (private) ----------
# Ingress is open, but every request needs a Google identity with run.invoker
# (see invokers below). Open it with `gcloud run services proxy`.
resource "google_cloud_run_v2_service" "app" {
  name                = "skills-catalog"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = var.deletion_protection

  template {
    service_account = google_service_account.run.email

    scaling {
      min_instance_count = 0
      max_instance_count = var.max_instances
    }

    volumes {
      name = "cloudsql"
      cloud_sql_instance {
        instances = [local.sql_connection]
      }
    }

    containers {
      image = var.image

      ports {
        container_port = 8080
      }
      resources {
        limits = {
          memory = "512Mi"
        }
      }
      env {
        name  = "ARCHIVE_BUCKET"
        value = google_storage_bucket.data.name
      }
      env {
        name = "DATABASE_URL"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.database_url.secret_id
            version = "latest"
          }
        }
      }
      volume_mounts {
        name       = "cloudsql"
        mount_path = "/cloudsql"
      }
      startup_probe {
        http_get {
          path = "/health"
        }
      }
    }
  }

  depends_on = [
    google_secret_manager_secret_version.database_url,
    google_secret_manager_secret_iam_member.run_reads,
    google_project_iam_member.run_sql_client,
  ]
}

# Private: only the listed accounts may call it (no allUsers binding).
# Removing an account from INVOKERS removes its access on the next apply.
resource "google_cloud_run_v2_service_iam_member" "invokers" {
  for_each = toset(local.invoker_members)
  name     = google_cloud_run_v2_service.app.name
  location = var.region
  role     = "roles/run.invoker"
  member   = each.value
}

# ---------- Cloud Run job: schema + seed ----------
# Runs backend/scripts/cloud_init.py. Terraform only defines it; infra-manager.sh
# executes it after every apply. Safe to run again.
resource "google_cloud_run_v2_job" "init" {
  name                = "skills-db-init"
  location            = var.region
  deletion_protection = var.deletion_protection

  template {
    template {
      service_account = google_service_account.run.email
      max_retries     = 0
      timeout         = "600s"

      volumes {
        name = "cloudsql"
        cloud_sql_instance {
          instances = [local.sql_connection]
        }
      }

      containers {
        image   = var.image
        command = ["python"]
        args    = ["scripts/cloud_init.py"]

        env {
          name  = "ARCHIVE_BUCKET"
          value = google_storage_bucket.data.name
        }
        env {
          name = "DATABASE_URL"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.database_url.secret_id
              version = "latest"
            }
          }
        }
        volume_mounts {
          name       = "cloudsql"
          mount_path = "/cloudsql"
        }
      }
    }
  }

  depends_on = [
    google_secret_manager_secret_version.database_url,
    google_secret_manager_secret_iam_member.run_reads,
    google_project_iam_member.run_sql_client,
  ]
}
