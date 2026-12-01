# Sauvegarde de la base (TD 8) : un CronJob lance chaque nuit pg_dump (image postgres, le
# meme binaire que la base), compresse vers un dossier de l'hote et garde les dernieres.
# Le script est dans un ConfigMap (terraform/, pas dans l'image) ; la restauration est
# decrite dans docs/runbook.md.

resource "kubernetes_config_map_v1" "backup_script" {
  metadata {
    name      = "backup-script"
    namespace = local.ns
  }
  data = {
    "sauvegarde.sh" = file("${path.module}/../scripts/sauvegarde.sh")
  }
}

resource "kubernetes_cron_job_v1" "backup" {
  metadata {
    name      = "backup"
    namespace = local.ns
    labels    = { "app.kubernetes.io/name" = "backup" }
  }

  spec {
    schedule                      = var.backup_schedule
    timezone                      = var.timezone
    concurrency_policy            = "Forbid"
    starting_deadline_seconds     = 3600
    successful_jobs_history_limit = 3
    failed_jobs_history_limit     = 3

    job_template {
      metadata {}
      spec {
        backoff_limit           = 1
        active_deadline_seconds = 600

        template {
          metadata {
            labels = {
              "app.kubernetes.io/name"    = "backup"
              "app.kubernetes.io/part-of" = "m2ops"
            }
          }

          spec {
            restart_policy                  = "Never"
            automount_service_account_token = false
            enable_service_links            = false

            security_context {
              run_as_non_root = true
              run_as_user     = 70 # postgres de l'image alpine
              run_as_group    = 70
              fs_group        = local.pod_user # pour ecrire dans le volume monte en 1000
              seccomp_profile {
                type = "RuntimeDefault"
              }
            }

            container {
              name    = "backup"
              image   = var.postgres_image
              command = ["sh", "/scripts/sauvegarde.sh"]

              # pg_dump d'une base de quelques dizaines de Mo : seul job sans limite jusqu'au
              # 01/12, sur une machine partagee
              resources {
                requests = { memory = "32Mi", cpu = "50m" }
                limits   = { memory = "256Mi" }
              }

              env_from {
                secret_ref {
                  name = kubernetes_secret_v1.db.metadata[0].name
                }
              }
              env {
                name  = "PGHOST"
                value = kubernetes_service_v1.db.metadata[0].name
              }
              env {
                name = "PGDATABASE"
                value_from {
                  secret_key_ref {
                    name = kubernetes_secret_v1.db.metadata[0].name
                    key  = "POSTGRES_DB"
                  }
                }
              }
              env {
                name = "PGUSER"
                value_from {
                  secret_key_ref {
                    name = kubernetes_secret_v1.db.metadata[0].name
                    key  = "POSTGRES_USER"
                  }
                }
              }
              env {
                name = "PGPASSWORD"
                value_from {
                  secret_key_ref {
                    name = kubernetes_secret_v1.db.metadata[0].name
                    key  = "POSTGRES_PASSWORD"
                  }
                }
              }
              env {
                name  = "BACKUP_GARDE"
                value = tostring(var.backup_garde)
              }

              security_context {
                allow_privilege_escalation = false
                read_only_root_filesystem  = true
                capabilities {
                  drop = ["ALL"]
                }
              }

              volume_mount {
                name       = "scripts"
                mount_path = "/scripts"
                read_only  = true
              }
              volume_mount {
                name       = "backups"
                mount_path = "/backups"
              }
              volume_mount {
                name       = "tmp"
                mount_path = "/tmp"
              }
            }

            volume {
              name = "scripts"
              config_map {
                name = kubernetes_config_map_v1.backup_script.metadata[0].name
              }
            }
            volume {
              name = "backups"
              host_path {
                path = "${var.appdata_dir}/backups"
                type = "Directory" # cree a la main, proprietaire 1000:1000
              }
            }
            volume {
              name = "tmp"
              empty_dir {}
            }
          }
        }
      }
    }
  }
}
