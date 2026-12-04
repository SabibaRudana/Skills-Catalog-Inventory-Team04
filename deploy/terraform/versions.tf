# Infrastructure Manager runs a Terraform 1.5.x release, so do not raise required_version past that.
terraform {
  required_version = ">= 1.5"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

# Project and region come from variables.tf; infra-manager.sh passes them from deploy/config.sh.
provider "google" {
  project = var.project_id
  region  = var.region
}
