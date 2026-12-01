# TD 9. L'infrastructure en code

Séance du 10 février 2027 (livré en grande partie), compétences C8.2. Version PDF : [td09-iac.pdf](td09-iac.pdf).

*Tout est décrit en Terraform depuis le TD 3. Ce qui manque se mesure sur la machine de production.*

## Ce que le TD demandait

Le TD 9 veut toute l'infrastructure en code avec son README, les secrets hors du dépôt, une commande de déploiement, une reconstruction de zéro chronométrée, l'inventaire et le coût, le chiffrement en transit et au repos, une optimisation chiffrée et une revue planifiée de la dérive.

| Attendu | Où le trouver | État |
|---|---|---|
| Infrastructure en code | terraform/ (base, CronJobs, édition, Grafana, Prometheus) | fait |
| Secrets hors du dépôt | .env ignoré, .env.example, Secrets Kubernetes, gitleaks | fait |
| Commande de déploiement | bin/tf, docs/deploiement.md | fait |
| Reconstruction chronométrée | docs/deploiement.md | à faire |
| Inventaire et coût | docs/infra.md | fait |
| Chiffrement | docs/securite.md | transit chiffré, disque non chiffré |
| Optimisation chiffrée | docs/infra.md | fait |
| Revue de dérive | docs/infra.md, docs/exploitation.md | planifiée chaque lundi |

*Tableau 1. Livrables du TD 9*

## Comment l'expliquer

Rien n'est cliqué. La base, les CronJobs, l'édition, Grafana, Prometheus, les rôles et les volumes sont décrits dans terraform/, et bin/tf transforme les variables du fichier .env en variables Terraform. Les mots de passe vivent dans des Secrets Kubernetes, référencés et jamais inscrits dans la description d'un pod. L'état Terraform, qui contient ces mots de passe en clair, reste chez Emilien en droits 600 et hors de git.

La dérive se vérifie avec terraform plan. Un écart signale qu'une ressource a été touchée à la main. Les 212 URL de flux sont en HTTPS, vérifiées une à une. L'édition, elle, est servie en HTTP sur le réseau interne, ce qui demandera une terminaison TLS avant toute exposition publique.

Déployer ou reconstruire :

```
bin/tf init -upgrade
bin/tf plan -out=plan.tfplan     # relire, rien ne doit être détruit sans raison
bin/tf apply plan.tfplan
```

Le relevé du 01/12 tranche le chiffrement au repos. Le disque de servemilien est en ext4 sans LUKS et n'est pas chiffré. Les articles sont publics, mais l'état Terraform et le .env contiennent des secrets, et nous l'écrivons comme un risque.

Les services permanents utilisent 199 Mio sur 1 536 Mio de limites, soit 13 %. Prometheus en prend 30 sur 512. Nous proposons de le passer à 256 Mio, ce qui rend 3,3 % de la mémoire d'une machine partagée, à confirmer après une semaine.

## Ce qui reste

La reconstruction de zéro chronométrée, idéalement par une autre équipe. Emilien doit aussi lancer bin/tf apply une fois pour le cache du modèle et la limite de la sauvegarde.
