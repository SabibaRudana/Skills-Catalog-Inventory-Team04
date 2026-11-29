output "service_url" {
  value = google_cloud_run_v2_service.app.uri
}

output "image_repository" {
  value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.skills.repository_id}/skills-catalog"
}

output "bucket" {
  value = google_storage_bucket.data.name
}

output "sql_connection_name" {
  value = google_sql_database_instance.db.connection_name
}
