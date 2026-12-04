output "service_url" {
  description = "Private service URL. Open it with `gcloud run services proxy skills-catalog --region <region> --port 8080`."
  value = google_cloud_run_v2_service.app.uri
}

output "image_repository" {
  description = "Where infra-manager.sh pushes the app image."
  value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.skills.repository_id}/skills-catalog"
}

output "bucket" {
  description = "Bucket for the seed spreadsheet (seed/) and the import/export archive (archive/)."
  value = google_storage_bucket.data.name
}

output "sql_connection_name" {
  description = "Cloud SQL connection name, for the Cloud SQL Auth Proxy or `gcloud sql connect`."
  value = google_sql_database_instance.db.connection_name
}
