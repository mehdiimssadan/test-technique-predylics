# Esquisse de l'architecture Google Cloud (non appliquée : jamais lancé avec `terraform apply`).

terraform {
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}

variable "project_id" { type = string }
variable "region"     { type = string, default = "europe-west1" }
variable "image"      { type = string } # ex. europe-west1-docker.pkg.dev/PROJET/depot/medecin:TAG

provider "google" {
  project = var.project_id
  region  = var.region
}

# Identité d'exécution du service (accès minimal)
resource "google_service_account" "medecin" {
  account_id   = "medecin-runtime"
  display_name = "Identité d'exécution du service ordonnances"
}

# Secrets : le jeton WhatsApp et la clé de signature ne sont jamais dans le code
resource "google_secret_manager_secret" "whatsapp_token" {
  secret_id = "whatsapp-token"
  replication { auto {} }
}

resource "google_secret_manager_secret" "app_secret" {
  secret_id = "whatsapp-app-secret"
  replication { auto {} }
}

# Le service peut lire ces secrets, et rien d'autre
resource "google_secret_manager_secret_iam_member" "token_reader" {
  secret_id = google_secret_manager_secret.whatsapp_token.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.medecin.email}"
}

resource "google_secret_manager_secret_iam_member" "app_secret_reader" {
  secret_id = google_secret_manager_secret.app_secret.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.medecin.email}"
}

# Service applicatif, relié à son identité d'exécution
resource "google_cloud_run_v2_service" "medecin" {
  name     = "medecin-ordonnances"
  location = var.region

  template {
    service_account = google_service_account.medecin.email # le lien demandé
    containers {
      image = var.image
      env {
        name = "WHATSAPP_TOKEN"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.whatsapp_token.secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "APP_SECRET"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.app_secret.secret_id
            version = "latest"
          }
        }
      }
      # PHONE_NUMBER_ID et VERIFY_TOKEN : même principe (autres secrets ou variables)
    }
  }

  depends_on = [
    google_secret_manager_secret_iam_member.token_reader,
    google_secret_manager_secret_iam_member.app_secret_reader,
  ]
}

# Meta doit pouvoir appeler le webhook : accès public, protégé par la signature
# vérifiée dans le code (APP_SECRET).
resource "google_cloud_run_v2_service_iam_member" "webhook_public" {
  name     = google_cloud_run_v2_service.medecin.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# --- Ressources décrites en commentaires ---
# Artifact Registry : stocke l'image Docker. Dépend du pipeline CI/CD qui la pousse.
# Base de données (Firestore ou Cloud SQL) : garde les messages déjà traités et les
#   ordonnances déjà envoyées. Obligatoire en production, car le disque de Cloud Run
#   est temporaire et la base SQLite actuelle serait perdue au redémarrage.
#   Le compte de service recevrait le rôle d'accès à cette base.
# Cloud Storage : ordonnances PDF autorisées, lecture seule pour le compte de service.
# Cloud Logging / Monitoring : journaux et alertes d'erreurs 5xx, sans données de santé.
# Workload Identity Federation : permet à GitHub Actions de déployer sans clé de compte
#   de service. Dépend du dépôt GitHub et d'un compte de service de déploiement.
# Exercice 1 (PIOLET) : un second service Cloud Run, son propre compte de service
#   et sa propre base, pour ne pas mélanger commandes et données médicales.