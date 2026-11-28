# Supervision de la machine et des etapes (TD 8) : node-exporter et Prometheus.
#
# - node-exporter lit /proc, /sys et / de l'hote en lecture seule (CPU, memoire, disque), et
#   le dossier data/metrics ou la collecte, les controles et l'edition ecrivent leurs
#   fichiers .prom (collecteur textfile).
# - Prometheus les interroge chaque minute et garde 15 jours. Aucun des deux n'est expose
#   hors du cluster : seul Grafana (datasource m2ops-prom) les lit.

locals {
  prometheus_config = yamlencode({
    global = { scrape_interval = "60s", evaluation_interval = "60s" }
    scrape_configs = [
      { job_name = "node", static_configs = [{ targets = ["node-exporter:9100"] }] },
      { job_name = "prometheus", static_configs = [{ targets = ["localhost:9090"] }] },
    ]
  })

  pod_security = {
    run_as_non_root = true
    run_as_user     = 65534 # nobody, utilisateur des images prom/*
    run_as_group    = 65534
  }
}

# --- node-exporter ------------------------------------------------------------

resource "kubernetes_service_v1" "node_exporter" {
  metadata {
    name      = "node-exporter"
    namespace = local.ns
  }
  spec {
    selector = { "app.kubernetes.io/name" = "node-exporter" }
    port {
      name        = "metrics"
      port        = 9100
      target_port = "metrics"
    }
  }
}

resource "kubernetes_deployment_v1" "node_exporter" {
  metadata {
    name      = "node-exporter"
    namespace = local.ns
    labels    = { "app.kubernetes.io/name" = "node-exporter" }
  }

  spec {
    replicas = 1 # un seul noeud k3s
    selector {
      match_labels = { "app.kubernetes.io/name" = "node-exporter" }
    }

    template {
      metadata {
        labels = {
          "app.kubernetes.io/name"    = "node-exporter"
          "app.kubernetes.io/part-of" = "m2ops"
        }
      }

      spec {
        automount_service_account_token = false
        enable_service_links            = false

        security_context {
          run_as_non_root = local.pod_security.run_as_non_root
          run_as_user     = local.pod_security.run_as_user
          run_as_group    = local.pod_security.run_as_group
          seccomp_profile {
            type = "RuntimeDefault"
          }
        }

        container {
          name  = "node-exporter"
          image = var.node_exporter_image
          args = [
            "--path.procfs=/host/proc",
            "--path.sysfs=/host/sys",
            "--path.rootfs=/host/root",
            "--collector.textfile.directory=/textfile",
            "--collector.filesystem.mount-points-exclude=^/(dev|proc|sys|run|var/lib/kubelet|var/lib/rancher)($|/)",
          ]

          port {
            name           = "metrics"
            container_port = 9100
          }

          resources {
            requests = { cpu = "10m", memory = "32Mi" }
            limits   = { memory = "64Mi" }
          }

          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }

          volume_mount {
            name       = "proc"
            mount_path = "/host/proc"
            read_only  = true
          }
          volume_mount {
            name       = "sys"
            mount_path = "/host/sys"
            read_only  = true
          }
          volume_mount {
            name              = "root"
            mount_path        = "/host/root"
            read_only         = true
            mount_propagation = "HostToContainer"
          }
          volume_mount {
            name       = "textfile"
            mount_path = "/textfile"
            read_only  = true
          }
        }

        volume {
          name = "proc"
          host_path { path = "/proc" }
        }
        volume {
          name = "sys"
          host_path { path = "/sys" }
        }
        volume {
          name = "root"
          host_path { path = "/" }
        }
        volume {
          name = "textfile"
          host_path {
            path = "${var.appdata_dir}/data/metrics"
            # cree a la main, proprietaire 1000:1000 : les jobs y ecrivent. Cree par k3s, il
            # appartiendrait a root et les jobs ne pourraient plus y ecrire.
            type = "Directory"
          }
        }
      }
    }
  }
}

# --- Prometheus ----------------------------------------------------------------

resource "kubernetes_config_map_v1" "prometheus" {
  metadata {
    name      = "prometheus"
    namespace = local.ns
  }
  data = {
    "prometheus.yml" = local.prometheus_config
  }
}

resource "kubernetes_service_v1" "prometheus" {
  metadata {
    name      = "prometheus"
    namespace = local.ns
  }
  spec {
    selector = { "app.kubernetes.io/name" = "prometheus" }
    port {
      name        = "http"
      port        = 9090
      target_port = "http"
    }
  }
}

resource "kubernetes_deployment_v1" "prometheus" {
  metadata {
    name      = "prometheus"
    namespace = local.ns
    labels    = { "app.kubernetes.io/name" = "prometheus" }
  }

  spec {
    replicas = 1
    strategy {
      type = "Recreate" # une seule instance sur le dossier de donnees
    }
    selector {
      match_labels = { "app.kubernetes.io/name" = "prometheus" }
    }

    template {
      metadata {
        labels = {
          "app.kubernetes.io/name"    = "prometheus"
          "app.kubernetes.io/part-of" = "m2ops"
        }
        annotations = {
          "m2ops/config-checksum" = sha256(local.prometheus_config)
        }
      }

      spec {
        automount_service_account_token = false
        enable_service_links            = false

        security_context {
          run_as_non_root = local.pod_security.run_as_non_root
          run_as_user     = local.pod_security.run_as_user
          run_as_group    = local.pod_security.run_as_group
          seccomp_profile {
            type = "RuntimeDefault"
          }
        }

        container {
          name  = "prometheus"
          image = var.prometheus_image
          args = [
            "--config.file=/etc/prometheus/prometheus.yml",
            "--storage.tsdb.path=/prometheus",
            "--storage.tsdb.retention.time=${var.prometheus_retention}",
          ]

          port {
            name           = "http"
            container_port = 9090
          }

          readiness_probe {
            http_get {
              path = "/-/ready"
              port = "http"
            }
            initial_delay_seconds = 10
            period_seconds        = 15
          }

          resources {
            requests = { cpu = "50m", memory = "128Mi" }
            limits   = { memory = "512Mi" }
          }

          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }

          volume_mount {
            name       = "config"
            mount_path = "/etc/prometheus"
            read_only  = true
          }
          volume_mount {
            name       = "data"
            mount_path = "/prometheus"
          }
        }

        volume {
          name = "config"
          config_map {
            name = kubernetes_config_map_v1.prometheus.metadata[0].name
          }
        }
        volume {
          name = "data"
          host_path {
            path = "${var.appdata_dir}/prometheus"
            type = "Directory" # cree a la main, proprietaire 65534:65534
          }
        }
      }
    }
  }
}
