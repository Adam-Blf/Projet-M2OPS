# Infrastructure

## Le choix de plateforme

Le cours propose Azure (crédit Azure for Students de 100 $) et accepte une autre plateforme
justifiée. La production tourne sur la machine d'Emilien, en k3s, depuis le TD 3 : tout y
est décrit en Terraform, et le crédit Azure reste en réserve.

| Besoin | Machine d'Emilien (retenu, accord du jury) | Azure (en réserve) |
|---|---|---|
| enchaînement planifié | CronJobs k3s | Container Apps Jobs |
| base | PostgreSQL 16 en StatefulSet | Azure Database for PostgreSQL, serveur flexible |
| édition publique | nginx non root, NodePort 30080 | Static Web Apps, ou un compte de stockage en site statique |
| coût | aucun coût d'hébergement | prélevé sur les 100 $, à estimer au calculateur Azure avant tout déploiement |
| effort | déjà en place, connu de l'équipe | un abonnement à ouvrir, des services nouveaux |

**Ce qu'Azure aurait donné** : une URL publique qui ne dépend pas d'une machine personnelle,
et une sauvegarde de base gérée. **Limite du choix retenu** : la gazette dépend de la
disponibilité de la machine d'Emilien et de son réseau ; l'URL n'est publique que si cette
machine l'est.

**Décision prise** : la production reste sur la machine d'Emilien jusqu'au jury externe,
avec l'accord explicite du jury (confirmé à l'équipe, noté le 2026-11-28). Aucun abonnement
Azure n'est ouvert : pas de budget ni d'alerte de coût à poser, le crédit reste en réserve.

## Inventaire des ressources

| Ressource | Lieu | Taille | Coût |
|---|---|---|---|
| machine `servemilien` (k3s, Debian 13) | chez Emilien, joignable par Tailscale | Intel Core i5-6400 (4 cœurs, 2,7 GHz), 7,7 Gio de mémoire, disque de 908 Go (3 % occupé), relevé le 2026-11-28 | aucun coût d'hébergement |

Ce que la gazette en utilise, limites mémoire déclarées dans k3s : PostgreSQL 512 Mo,
collecte 256 Mo, nettoyage 384 Mo, matin 1,5 Go (modèle d'embeddings), purge 128 Mo,
édition 64 Mo, Grafana 384 Mo, Prometheus 512 Mo, node-exporter 64 Mo. Disque : les données brutes de 7 jours,
le modèle (environ 500 Mo, une fois), les éditions (environ 30 Ko par jour).

## Accès des membres de l'équipe

Chaque membre a un compte sur `servemilien`, joint par Tailscale (`ssh <compte>@100.82.50.60`),
avec une clé SSH personnelle. Le projet y est en lecture seule (`~/cours/mon-projet`). Seul
Emilien détient le kubeconfig de k3s et l'état Terraform (`terraform/terraform.tfstate`, en
600, qui contient les mots de passe) : c'est lui qui lance `bin/tf apply`. Procédure :
`docs/deploiement.md`.
