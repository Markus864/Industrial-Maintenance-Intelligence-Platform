variable "project_id"    { type = string }
variable "zone"          { type = string }
variable "machine_type"  { type = string }
variable "disk_size_gb"  { type = number }
variable "network_tags"  { type = list(string) }
variable "subnetwork"    { type = string }
variable "env"           { type = string }

data "google_compute_image" "ubuntu" {
  family  = "ubuntu-2404-lts-amd64"
  project = "ubuntu-os-cloud"
}

resource "google_service_account" "imip_vm" {
  account_id   = "imip-${var.env}-vm-sa"
  display_name = "IMIP ${var.env} VM Service Account"
  project      = var.project_id
}

resource "google_compute_instance" "imip" {
  name         = "imip-${var.env}-vm"
  machine_type = var.machine_type
  zone         = var.zone
  project      = var.project_id
  tags         = var.network_tags

  boot_disk {
    initialize_params {
      image = data.google_compute_image.ubuntu.self_link
      size  = var.disk_size_gb
      type  = "pd-ssd"
    }
  }

  network_interface {
    subnetwork = var.subnetwork
    access_config {}  # Ephemeral external IP for browser access
  }

  service_account {
    email  = google_service_account.imip_vm.email
    scopes = ["cloud-platform"]
  }

  metadata = {
    enable-oslogin = "TRUE"
    startup-script = file("${path.module}/startup.sh")
  }

  shielded_instance_config {
    enable_secure_boot          = true
    enable_vtpm                 = true
    enable_integrity_monitoring = true
  }

  lifecycle {
    ignore_changes = [metadata["ssh-keys"]]
  }
}

resource "google_iap_tunnel_instance_iam_member" "ssh" {
  project  = var.project_id
  zone     = var.zone
  instance = google_compute_instance.imip.name
  role     = "roles/iap.tunnelResourceAccessor"
  member   = "serviceAccount:${google_service_account.imip_vm.email}"
}

output "instance_name"         { value = google_compute_instance.imip.name }
output "instance_self_link"    { value = google_compute_instance.imip.self_link }
output "service_account_email" { value = google_service_account.imip_vm.email }
output "external_ip"           { value = google_compute_instance.imip.network_interface[0].access_config[0].nat_ip }
