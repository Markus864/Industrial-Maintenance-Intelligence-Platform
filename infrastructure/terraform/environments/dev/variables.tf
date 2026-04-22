variable "project_id" {
  description = "GCP Project ID"
  type        = string
}

variable "region" {
  description = "GCP region"
  type        = string
  default     = "us-central1"
}

variable "zone" {
  description = "GCP zone"
  type        = string
  default     = "us-central1-c"
}

variable "vm_machine_type" {
  description = "Compute Engine machine type (~$140-180/mo per SOW estimate)"
  type        = string
  default     = "e2-medium"   # 4 vCPU, 16 GB RAM
}

variable "vm_disk_size_gb" {
  description = "Boot disk size in GB"
  type        = number
  default     = 100
}

variable "db_tier" {
  description = "Cloud SQL machine tier (~$50-80/mo per SOW estimate)"
  type        = string
  default     = "db-g1-small"
}

variable "db_password" {
  description = "PostgreSQL imip_user password"
  type        = string
  sensitive   = true
}
