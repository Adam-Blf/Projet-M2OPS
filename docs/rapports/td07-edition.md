# TD 7. Livrer la gazette : l'édition de 7 h

Séance du 18 janvier 2027 (livré en avance), compétences C7.3, C7.4, C8.2. Version PDF : [td07-edition.pdf](td07-edition.pdf).

*L'édition se construit, se contrôle et se publie seule. Il reste à l'allumer sur la machine de production.*

## Ce que le TD demandait

Le TD 7 attend le générateur d'édition, son archive et une URL stable, des contrôles en sortie testés, l'enchaînement planifié à 7 h, le déploiement décrit en code, le journal de bord, le délai entre un commit et l'édition qui l'embarque, puis l'inventaire et le coût de l'infrastructure.

| Attendu | Où le trouver | État |
|---|---|---|
| Générateur et gabarit | src/edition.py, src/publish.py, config/edition.yaml | fait |
| Archive et URL stable | index.html, edition.json, archives.html | fait |
| Contrôles en sortie | edition.check, tests/test_edition.py, table editions | fait |
| Enchaînement planifié | src/matin.py, CronJob à 6 h 50 | fait |
| Déploiement en code | terraform/edition.tf, cronjobs.tf, postgres.tf | décrit, pas appliqué |
| Journal et exploitation | docs/journal.md, docs/exploitation.md | fait |
| Délai commit vers édition | docs/ci-cd.md | à mesurer |
| Inventaire et coût | docs/infra.md | fait |

*Tableau 1. Livrables du TD 7*

## Comment l'expliquer

À 6 h 50, src/matin.py regroupe les articles nettoyés dans la nuit avec la version du modèle en service, choisit trois à cinq titres de sources différentes par thème et passe l'édition aux contrôles. Elle est refusée s'il n'y a aucun thème valide, si un thème est trop maigre, si un article a passé la limite de fraîcheur, si un lien apparaît deux fois, si la couverture est insuffisante ou si la génération finit après l'heure limite.

Une édition refusée ne paraît pas. Celle d'hier reste à l'URL stable, la table editions garde le motif, et l'alerte de 7 h 30 sonne. L'édition est servie par nginx non root, en lecture seule.

La production tourne en k3s sur la machine d'Emilien, pour un coût nul, avec l'accord du jury noté le 28/11. Azure reste chiffré en réserve dans docs/infra.md. Le premier enchaînement complet, joué le 28/11 sur la base de démonstration, a donné 30 thèmes et 2 770 articles couverts, avec un regroupement en 12 secondes.

Jouer l'enchaînement hors de 7 h :

```
python -m src.matin --hors-horaire
```

## Ce qui reste

Emilien doit lancer bin/tf apply sur servemilien, puis noter la première édition de 7 h dans le journal de bord. Le délai complet entre un commit et l'édition se mesurera à ce moment-là. La durée de la CI, elle, est déjà mesurée.
