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
| Chiffrement | docs/securite.md | en transit vérifié, au repos à écrire |
| Revue de dérive | terraform plan, docs/exploitation.md | à planifier |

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

## Ce qui reste

La reconstruction de zéro chronométrée, idéalement faite par une autre équipe, l'état du chiffrement au repos (disque de l'hôte chiffré ou non), la revue de dérive planifiée et une optimisation chiffrée. Tout dépend de servemilien et revient à Emilien, qui tient l'état Terraform.
