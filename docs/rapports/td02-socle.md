# TD 2. Le socle : dépôt, conteneurs, première CI

Séance du 13 novembre 2026, compétences C7.1, C7.2. Version PDF : [td02-socle.pdf](td02-socle.pdf).

*Un push sur main produit une image testée et publiée, et une personne extérieure lance le projet en deux commandes.*

## Ce que le TD demandait

Le socle réunit les conteneurs (Dockerfile, docker-compose.yml), deux scripts de lancement, un premier module qui lit une source et produit du JSON avec son test, et une CI qui enchaîne lint, tests, build et publication. La séance se termine quand un push sur main publie une image taguée et qu'une CI rouge bloque la fusion.

| Attendu | Où le trouver | État |
|---|---|---|
| Conteneurs | Dockerfile (Python 3.12, utilisateur non root), docker-compose.yml | fait |
| Deux commandes | bin/dev puis bin/test | fait |
| Module source vers JSON | src/export_json.py, tests/test_export_json.py | fait |
| CI | .github/workflows/ci.yml, dix étapes | fait |
| Image taguée | ghcr.io/adam-blf/projet-m2ops | fait |
| CI rouge bloque | protection de main, check build-and-test exigé | voir écart |
| Documentation | README.md, CONTRIBUTING.md, docs/ci-cd.md, docs/ci-github.md | fait |

*Tableau 1. Livrables du TD 2*

## Comment l'expliquer

À chaque push, GitHub prête une machine Ubuntu neuve et démarre un PostgreSQL jetable à côté. Les étapes s'enchaînent et la première qui échoue arrête tout. Une image n'est jamais publiée si un test casse. Une pull request fait tout le parcours sauf la publication, puisque son code n'a pas encore été relu.

| Étape | Ce qui la fait échouer |
|---|---|
| lint (ruff, flake8) | une erreur de style ou un import inutile |
| tests (pytest, 107 tests) | un test rouge, y compris contre la vraie base |
| évaluation du modèle | une configuration qui dégrade les thèmes (TD 6) |
| gitleaks | un secret commité, sur tout l'historique (TD 8) |
| build | une image qui ne se construit pas |
| trivy | une faille critique ou haute corrigeable dans l'image (TD 8) |
| publication | jamais depuis une pull request |

*Tableau 2. Ce que la CI bloque*

Chaque image porte le sha du commit dans son tag et dans ses labels OCI, si bien qu'on sait toujours d'où vient ce qui tourne. Sur main, la CI dure entre 1 min 42 s et 1 min 57 s (trois fusions des 30/11 et 01/12).

Démonstration en deux commandes :

```
bin/dev     # base, migrations, première collecte
bin/test    # ruff, flake8, pytest
```

## Écart

La protection de main n'est pas appliquée aux administrateurs. La fusion des branches du 01/12 est passée directement et la CI est devenue verte juste après. Pour que la règle vaille aussi pour nous, il faut cocher « Do not allow bypassing the above settings » dans les réglages de la branche.
