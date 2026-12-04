variable "project_id" {
  description = "GCP project ID (not the display name; see `gcloud projects list`)."
  type        = string
  default     = "skills-catalog-and-inventory"
}

variable "region" {
  description = "Region for every resource (Cloud Run, Cloud SQL, bucket, Artifact Registry)."
  type        = string
  default     = "us-central1"
}

variable "image" {
  description = "Container image for the service and init job. The default is Google's hello image so the first apply can run before your image is built; deploy/infra-manager.sh then re-applies with the real image."
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}

variable "invokers" {
  description = "Comma-separated IAM members allowed to call the private service, e.g. \"user:a@gmail.com,user:b@gmail.com\"."
  type        = string
  default     = ""
}

variable "sql_tier" {
  description = "Cloud SQL machine tier. db-f1-micro is the cheapest shared-core tier."
  type        = string
  default     = "db-f1-micro"
}

variable "db_name" {
  description = "PostgreSQL database the app uses."
  type        = string
  default     = "workforce_planner"
}

variable "db_user" {
  description = "PostgreSQL user the app connects as. Its password is generated."
  type        = string
  default     = "app"
}

variable "max_instances" {
  description = "Cloud Run max instances. Keep small: a db-f1-micro allows few connections."
  type        = number
  default     = 3
}

variable "deletion_protection" {
  description = "Protects the Cloud SQL instance and Cloud Run resources from accidental deletion. Off by default so `infra-manager.sh down` can remove everything; set true to make down fail instead."
  type        = bool
  default     = false
}
