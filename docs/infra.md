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
édition 64 Mo, Grafana 384 Mo, Prometheus 512 Mo, node-exporter 64 Mo, sauvegarde 256 Mo. Disque : les données brutes de 7 jours,
le modèle (environ 500 Mo, une fois), les éditions (environ 30 Ko par jour).

## Consommation mesurée et optimisation proposée

Relevé du 01/12 sur `servemilien` (`kubectl top pods`, une heure après le déploiement),
pour les services qui tournent en permanence :

| Service | Limite | Utilisé | Part |
|---|---|---|---|
| PostgreSQL | 512 Mio | 37 Mio | 7 % |
| Grafana | 384 Mio | 116 Mio | 30 % |
| Prometheus | 512 Mio | 30 Mio | 6 % |
| node-exporter | 64 Mio | 12 Mio | 19 % |
| édition (nginx) | 64 Mio | 4 Mio | 6 % |
| **total** | **1 536 Mio** | **199 Mio** | **13 %** |

La base pèse 11 Mo et les dossiers de données moins de 2 Mo. Les limites ont été posées
large, avant toute mesure.

**Optimisation proposée** : passer Prometheus de 512 à 256 Mio. Il garde 15 jours de
métriques d'un seul nœud et d'une poignée de jobs, et en utilise 30. Cela rend 256 Mio, soit
3,3 % des 7,7 Gio d'une machine que la gazette partage avec les services d'Emilien. On garde
PostgreSQL à 512 Mio (son cache grossira avec les articles propres et les vecteurs) et le job
`matin` à 1,5 Gio, que le modèle d'embeddings occupe au chargement. En euros, le gain est nul
sur une machine personnelle ; sur Azure il se traduirait par une taille d'instance plus
petite. À confirmer par un second relevé après une semaine de production, avant d'appliquer.

## Revue de la dérive

Ce qui tourne doit être ce qui est décrit. La vérification tient en une commande, lancée
par Emilien (il détient l'état) chaque lundi, et à chaque fois qu'on soupçonne un geste à
la main :

```bash
bin/tf plan -detailed-exitcode   # 0 : aucune dérive ; 2 : un écart à lire avant tout apply
```

Un code 2 sans commit correspondant est une modification faite hors de Terraform : on la
reporte dans le code ou on l'annule, et on l'écrit au journal de bord.

## Accès des membres de l'équipe

Chaque membre a un compte sur `servemilien`, joint par Tailscale (`ssh <compte>@100.82.50.60`),
avec une clé SSH personnelle. Le projet y est en lecture seule (`~/cours/mon-projet`). Seul
Emilien détient le kubeconfig de k3s et l'état Terraform (`terraform/terraform.tfstate`, en
600, qui contient les mots de passe) : c'est lui qui lance `bin/tf apply`. Procédure :
`docs/deploiement.md`.
