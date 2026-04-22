terraform {
  required_version = ">= 1.9"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
  backend "gcs" {
    bucket = "your-project-terraform-state"
    prefix = "dev/terraform/state"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# ---- Networking ----
module "networking" {
  source     = "../../modules/networking"
  project_id = var.project_id
  region     = var.region
  env        = "dev"
}

# ---- Compute Engine VM ----
module "vm" {
  source       = "../../modules/gcp-vm"
  project_id   = var.project_id
  zone         = var.zone
  machine_type = var.vm_machine_type
  disk_size_gb = var.vm_disk_size_gb
  network_tags = ["imip-dev", "http-server", "https-server"]
  subnetwork   = module.networking.subnetwork_self_link
  env          = "dev"
}

# ---- Cloud SQL PostgreSQL 15 ----
module "cloud_sql" {
  source                 = "../../modules/cloud-sql"
  project_id             = var.project_id
  region                 = var.region
  db_name                = "imip_dev"
  db_tier                = var.db_tier
  private_network        = module.networking.network_self_link
  private_vpc_connection = module.networking.private_vpc_connection
  db_password            = var.db_password
  env                    = "dev"
}

# ---- Cloud Storage (document storage) ----
module "storage" {
  source      = "../../modules/cloud-storage"
  project_id  = var.project_id
  region      = var.region
  bucket_name = "${var.project_id}-imip-documents-dev"
  env         = "dev"
}

resource "google_secret_manager_secret" "db_password" {
  secret_id = "imip-dev-db-password"
  project   = var.project_id
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "vm_db_password" {
  secret_id = google_secret_manager_secret.db_password.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${module.vm.service_account_email}"
}

# ---- GCP Secret Manager ----
resource "google_secret_manager_secret" "jwt_secret" {
  secret_id = "imip-dev-jwt-secret-key"
  project   = var.project_id
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret" "anthropic_api_key" {
  secret_id = "imip-dev-anthropic-api-key"
  project   = var.project_id
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret" "emaint_api_key" {
  secret_id = "imip-dev-emaint-api-key"
  project   = var.project_id
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret" "edge_api_key" {
  secret_id = "imip-dev-edge-api-key"
  project   = var.project_id
  replication {
    auto {}
  }
}

# ---- IAM: VM service account can read secrets ----
resource "google_secret_manager_secret_iam_member" "vm_jwt" {
  secret_id = google_secret_manager_secret.jwt_secret.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${module.vm.service_account_email}"
}

resource "google_secret_manager_secret_iam_member" "vm_anthropic" {
  secret_id = google_secret_manager_secret.anthropic_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${module.vm.service_account_email}"
}

resource "google_secret_manager_secret_iam_member" "vm_emaint" {
  secret_id = google_secret_manager_secret.emaint_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${module.vm.service_account_email}"
}

resource "google_secret_manager_secret_iam_member" "vm_edge" {
  secret_id = google_secret_manager_secret.edge_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${module.vm.service_account_email}"
}

# ---- IAM: VM service account can call Vertex AI (Gemini / Gemma) ----
resource "google_project_iam_member" "vm_vertex_ai" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${module.vm.service_account_email}"
}

# ---- IAM: VM service account can read/write to storage ----
resource "google_storage_bucket_iam_member" "vm_storage" {
  bucket = module.storage.bucket_name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${module.vm.service_account_email}"
}

# ---- Cloud Armor WAF ----
resource "google_compute_security_policy" "imip_waf" {
  name    = "imip-waf-dev"
  project = var.project_id

  rule {
    action   = "deny(403)"
    priority = 1000
    match {
      expr { expression = "evaluatePreconfiguredExpr('sqli-stable')" }
    }
    description = "Block SQL injection"
  }

  rule {
    action   = "deny(403)"
    priority = 1001
    match {
      expr { expression = "evaluatePreconfiguredExpr('xss-stable')" }
    }
    description = "Block XSS"
  }

  rule {
    action   = "deny(403)"
    priority = 1002
    match {
      expr { expression = "evaluatePreconfiguredExpr('rce-stable')" }
    }
    description = "Block RCE"
  }

  rule {
    action   = "deny(403)"
    priority = 1003
    match {
      expr { expression = "evaluatePreconfiguredExpr('lfi-stable')" }
    }
    description = "Block LFI"
  }

  # Rate limit auth endpoint
  rule {
    action   = "throttle"
    priority = 900
    match {
      expr { expression = "request.path.matches('/api/v1/auth/.*')" }
    }
    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      rate_limit_threshold {
        count        = 10
        interval_sec = 60
      }
    }
    description = "Rate limit auth endpoint"
  }

  rule {
    action   = "allow"
    priority = 2147483647
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
    description = "Default allow"
  }
}

# ---- Outputs ----
output "vm_instance_name"    { value = module.vm.instance_name }
output "vm_external_ip"      { value = module.vm.external_ip }
output "db_connection_name"  { value = module.cloud_sql.connection_name }
output "db_private_ip"       { value = module.cloud_sql.private_ip }
output "storage_bucket"      { value = module.storage.bucket_name }
