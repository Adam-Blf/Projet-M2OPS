# CI/CD : la stratégie retenue

## Le circuit

```mermaid
flowchart LR
  C["commit sur une branche"] --> PR["PR (/ship)"]
  PR --> CI["CI : lint, tests avec PostgreSQL,<br/>évaluation du modèle, gitleaks, build, trivy"]
  CI -->|rouge| X["pas de merge"]
  CI -->|verte| M["merge sur main"]
  M --> I["image publiée sur ghcr.io<br/>tags sha, date-sha, latest"]
  I --> D["déploiement : bin/tf apply"]
  D --> E["édition de 7 h qui l'embarque"]
```

| Étape | Outil | Ce qui bloque |
|---|---|---|
| lint | ruff, flake8 | une erreur de style ou un import inutile |
| tests | pytest, 107 tests dont les tests base contre un vrai PostgreSQL | un test rouge |
| évaluation du modèle | `python -m src.eval_ci` sur l'instantané des vecteurs d'hier | une configuration recalée |
| secrets | gitleaks sur tout l'historique | un secret commité |
| build | `docker build` avec `GIT_SHA` | une image qui ne se construit pas |
| scan de l'image | trivy, CVE critiques et hautes corrigeables | une faille corrigeable |
| publication | ghcr.io, jamais depuis une PR | seulement après merge |

Alternatives écartées : GitLab CI (le dépôt est sur GitHub), Jenkins (un serveur de plus à
administrer), ArgoCD (un composant de plus dans k3s, pour une seule application déployée au
plus une fois par jour).

## Le délai commit vers édition

Le temps entre un commit et la première édition publiée qui l'embarque : commit, CI, image,
déploiement, édition de 7 h. Ce n'est pas la durée de la CI.

**Méthode** : un commit anodin (une ligne de doc), puis l'heure de chaque étape : fin de la
CI (onglet Actions), image publiée (ghcr.io), déploiement (`bin/tf apply`), première édition
dont le run porte le nouveau code (`runs.code_version`).

| Mesure | Valeur |
|---|---|
| durée de la CI sur `main` | 1 min 42 s à 1 min 57 s (trois merges des 30/11 et 01/12) |
| délai commit vers édition | à mesurer au premier déploiement sur la machine d'Emilien |

Le délai est dominé par l'attente de 6 h 50 : un merge à 10 h n'arrive dans l'édition que le
lendemain matin, soit environ 21 h au plus.
