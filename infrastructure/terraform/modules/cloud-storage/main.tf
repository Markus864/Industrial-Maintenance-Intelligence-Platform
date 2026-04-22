variable "project_id"   { type = string }
variable "region"       { type = string }
variable "bucket_name"  { type = string }
variable "env"          { type = string }

resource "google_storage_bucket" "documents" {
  name                        = var.bucket_name
  location                    = var.region
  project                     = var.project_id
  force_destroy               = false
  uniform_bucket_level_access = true

  versioning { enabled = true }

  lifecycle_rule {
    condition { num_newer_versions = 5 }
    action    { type = "Delete" }
  }

  cors {
    origin          = ["https://*"]
    method          = ["GET"]
    response_header = ["Content-Type"]
    max_age_seconds = 3600
  }
}

# Prevent public access
resource "google_storage_bucket_iam_binding" "no_public" {
  bucket = google_storage_bucket.documents.name
  role   = "roles/storage.objectViewer"
  members = []
}

output "bucket_name" { value = google_storage_bucket.documents.name }
output "bucket_url"  { value = google_storage_bucket.documents.url }
