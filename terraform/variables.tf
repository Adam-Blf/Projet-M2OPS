# Parametres du deploiement. Les valeurs par defaut correspondent au serveur du projet ;
# les identifiants PostgreSQL viennent de .env (bin/tf les passe en TF_VAR_*).

variable "kubeconfig_path" {
  description = "Fichier kubeconfig du cluster k3s"
  type        = string
  default     = "~/.kube/config"
}

variable "namespace" {
  description = "Namespace Kubernetes du projet"
  type        = string
  default     = "m2ops"
}

variable "appdata_dir" {
  description = "Dossier du serveur qui recoit les donnees (postgres/, data/, grafana/)"
  type        = string
  default     = "/srv/appdata/m2ops"
}

# --- PostgreSQL -------------------------------------------------------------

variable "postgres_image" {
  type    = string
  default = "docker.io/library/postgres:16-alpine"
}

variable "postgres_db" {
  description = "Nom de la base (POSTGRES_DB du .env)"
  type        = string
}

variable "postgres_user" {
  description = "Proprietaire de la base (POSTGRES_USER du .env)"
  type        = string
}

variable "postgres_password" {
  description = "Mot de passe de postgres_user (POSTGRES_PASSWORD du .env)"
  type        = string
  sensitive   = true
}

# --- Collecte et purge ------------------------------------------------------

variable "collector_image" {
  description = "Image de la collecte et de la purge"
  type        = string
  default     = "localhost/m2ops-collector:0.1"
}

variable "collector_image_pull_policy" {
  description = "Never tant que l'image est importee a la main ; Always avec ghcr.io"
  type        = string
  default     = "Never"
}

variable "timezone" {
  type    = string
  default = "Europe/Paris"
}

variable "collect_schedule" {
  description = "Frequence de la collecte (format cron, heure de Paris) : toutes les 30 min (TD 3)"
  type        = string
  default     = "*/30 * * * *"
}

variable "purge_schedule" {
  description = "Heure de la purge (format cron, heure de Paris)"
  type        = string
  default     = "30 7 * * *"
}

variable "clean_schedule" {
  description = "Nettoyage et controles qualite (format cron) : 15 min apres chaque collecte"
  type        = string
  default     = "15,45 * * * *"
}

variable "matin_schedule" {
  description = "Enchainement du matin (format cron) : themes evalues, edition, controles, publication avant 7 h"
  type        = string
  default     = "50 6 * * *"
}

variable "edition_image" {
  description = "Serveur de fichiers de l'edition (nginx non root, port 8080)"
  type        = string
  default     = "docker.io/nginxinc/nginx-unprivileged:1.27-alpine"
}

variable "edition_node_port" {
  description = "Port de l'URL stable de l'edition sur la machine"
  type        = number
  default     = 30080
}

variable "alert_webhook_url" {
  description = "Webhook Discord ou Slack des alertes qualite (vide = journal seulement)"
  type        = string
  default     = ""
  sensitive   = true
}

variable "retention_days" {
  description = "Nombre de jours conserves avant purge"
  type        = number
  default     = 7
}

variable "sources" {
  description = "Noms des sources a collecter (colonne nom de sources.csv) ; liste vide = toutes les sources principales, et leurs secours si besoin"
  type        = list(string)
  default     = []
}

# --- Grafana ----------------------------------------------------------------

variable "grafana_image" {
  type    = string
  default = "docker.io/grafana/grafana-oss:12.4.3"
}

variable "grafana_node_port" {
  description = "Port ouvert sur le serveur pour Grafana (plage 30000-32767)"
  type        = number
  default     = 30300
}

variable "grafana_root_url" {
  type    = string
  default = "http://servemilien:30300/"
}

# --- Supervision (TD 8) ----------------------------------------------------------

variable "prometheus_image" {
  type    = string
  default = "docker.io/prom/prometheus:v3.5.0"
}

variable "node_exporter_image" {
  type    = string
  default = "docker.io/prom/node-exporter:v1.9.1"
}

variable "prometheus_retention" {
  description = "Duree de conservation des metriques"
  type        = string
  default     = "15d"
}

variable "backup_schedule" {
  description = "Heure de la sauvegarde de la base (format cron, heure de Paris)"
  type        = string
  default     = "20 7 * * *" # avant la purge de 7 h 30
}

variable "backup_garde" {
  description = "Nombre de sauvegardes conservees"
  type        = number
  default     = 14
}
