variable "project_id"            { type = string }
variable "region"               { type = string }
variable "db_name"              { type = string }
variable "db_tier"              { type = string }
variable "private_network"      { type = string }
variable "private_vpc_connection" { type = string }
variable "env"                  { type = string }

resource "google_sql_database_instance" "imip" {
  depends_on = [var.private_vpc_connection]
  name             = "imip-${var.env}-postgres"
  database_version = "POSTGRES_15"
  region           = var.region
  project          = var.project_id

  deletion_protection = false  # Set true before go-live

  settings {
    tier = var.db_tier

    ip_configuration {
      ipv4_enabled    = false
      private_network = var.private_network
    }

    backup_configuration {
      enabled                        = true
      start_time                     = "03:00"
      point_in_time_recovery_enabled = true
      backup_retention_settings {
        retained_backups = 7
      }
    }

    database_flags {
      name  = "max_connections"
      value = "100"
    }
  }
}

resource "google_sql_database" "imip" {
  name     = var.db_name
  instance = google_sql_database_instance.imip.name
  project  = var.project_id
}

resource "google_sql_user" "imip" {
  name     = "imip_user"
  instance = google_sql_database_instance.imip.name
  password = var.db_password
  project  = var.project_id
}

variable "db_password" {
  type      = string
  sensitive = true
}

output "connection_name" { value = google_sql_database_instance.imip.connection_name }
output "private_ip"      { value = google_sql_database_instance.imip.private_ip_address }
