# Le serveur de l'edition (TD 7) : un nginx non root qui sert data/editions en lecture seule.
# URL stable : http://<machine>:<edition_node_port>/ (edition du jour), /edition.json (contrat
# de sortie), /archives.html (editions precedentes). Aucune ecriture possible depuis ce pod.

resource "kubernetes_config_map_v1" "edition_nginx" {
  metadata {
    name      = "edition-nginx"
    namespace = local.ns
  }
  data = {
    "default.conf" = <<-NGINX
      server {
        listen 8080;
        root /usr/share/nginx/html;
        index index.html;
        add_header X-Content-Type-Options nosniff always;
        add_header Content-Security-Policy "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; font-src 'self'" always;
        location = /edition.json { add_header Cache-Control "no-cache" always; }
        location / { try_files $uri $uri/ =404; }
      }
    NGINX
  }
}

resource "kubernetes_service_v1" "edition" {
  metadata {
    name      = "edition"
    namespace = local.ns
    labels = {
      "app.kubernetes.io/name" = "edition"
    }
  }
  spec {
    type = "NodePort"
    selector = {
      "app.kubernetes.io/name" = "edition"
    }
    port {
      name        = "http"
      port        = 8080
      target_port = "http"
      node_port   = var.edition_node_port
    }
  }
}

resource "kubernetes_deployment_v1" "edition" {
  metadata {
    name      = "edition"
    namespace = local.ns
    labels = {
      "app.kubernetes.io/name" = "edition"
    }
  }
  spec {
    replicas = 1
    selector {
      match_labels = {
        "app.kubernetes.io/name" = "edition"
      }
    }
    template {
      metadata {
        labels = {
          "app.kubernetes.io/name"    = "edition"
          "app.kubernetes.io/part-of" = "m2ops"
        }
        annotations = {
          # la conf change -> le pod redemarre
          "m2ops/nginx-conf" = sha256(kubernetes_config_map_v1.edition_nginx.data["default.conf"])
        }
      }
      spec {
        automount_service_account_token = false
        enable_service_links            = false
        security_context {
          run_as_non_root = true
          run_as_user     = 101
          run_as_group    = 101
          seccomp_profile {
            type = "RuntimeDefault"
          }
        }
        container {
          name  = "nginx"
          image = var.edition_image
          port {
            name           = "http"
            container_port = 8080
          }
          resources {
            requests = {
              cpu    = "10m"
              memory = "16Mi"
            }
            limits = {
              memory = "64Mi"
            }
          }
          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }
          readiness_probe {
            http_get {
              path = "/index.html"
              port = "http"
            }
            period_seconds = 30
          }
          volume_mount {
            name       = "editions"
            mount_path = "/usr/share/nginx/html"
            read_only  = true
          }
          volume_mount {
            name       = "conf"
            mount_path = "/etc/nginx/conf.d"
            read_only  = true
          }
          volume_mount {
            name       = "tmp"
            mount_path = "/tmp"
          }
        }
        volume {
          name = "editions"
          host_path {
            path = "${var.appdata_dir}/data/editions"
            type = "DirectoryOrCreate"
          }
        }
        volume {
          name = "conf"
          config_map {
            name = kubernetes_config_map_v1.edition_nginx.metadata[0].name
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
