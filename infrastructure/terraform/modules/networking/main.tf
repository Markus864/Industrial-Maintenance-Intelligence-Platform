variable "project_id" { type = string }
variable "region"     { type = string }
variable "env"        { type = string }

resource "google_compute_network" "imip" {
  name                    = "imip-${var.env}-vpc"
  project                 = var.project_id
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "imip" {
  name          = "imip-${var.env}-subnet"
  project       = var.project_id
  region        = var.region
  network       = google_compute_network.imip.id
  ip_cidr_range = "10.10.0.0/24"
}

resource "google_compute_firewall" "allow_https" {
  name    = "imip-${var.env}-allow-https"
  project = var.project_id
  network = google_compute_network.imip.name

  allow {
    protocol = "tcp"
    ports    = ["443", "80"]
  }
  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["imip-${var.env}"]
}

resource "google_compute_firewall" "allow_ssh_iap" {
  name    = "imip-${var.env}-allow-ssh-iap"
  project = var.project_id
  network = google_compute_network.imip.name

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
  # IAP tunnel source only — no direct SSH from internet
  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["imip-${var.env}"]
}

resource "google_compute_firewall" "deny_all_ingress" {
  name     = "imip-${var.env}-deny-ingress"
  project  = var.project_id
  network  = google_compute_network.imip.name
  priority = 65534

  deny { protocol = "all" }
  source_ranges = ["0.0.0.0/0"]
}

resource "google_compute_router" "imip" {
  name    = "imip-${var.env}-router"
  project = var.project_id
  region  = var.region
  network = google_compute_network.imip.id
}

resource "google_compute_router_nat" "imip" {
  name                               = "imip-${var.env}-nat"
  project                            = var.project_id
  router                             = google_compute_router.imip.name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
}

# ---- Private Services Connection (required for Cloud SQL private IP) ----
resource "google_compute_global_address" "private_ip_range" {
  name          = "imip-${var.env}-private-ip-range"
  project       = var.project_id
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.imip.id
}

resource "google_service_networking_connection" "private_vpc" {
  network                 = google_compute_network.imip.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_ip_range.name]
}

output "network_self_link"      { value = google_compute_network.imip.self_link }
output "subnetwork_self_link"   { value = google_compute_subnetwork.imip.self_link }
output "private_vpc_connection" { value = google_service_networking_connection.private_vpc.id }
