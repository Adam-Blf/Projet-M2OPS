# TD 4. Nettoyer, contrôler, stocker

Séance du 30 novembre 2026, compétences C7.3. Version PDF : [td04-nettoyage.pdf](td04-nettoyage.pdf).

*Quatorze règles nommées séparent le bruit des articles, et rien de ce qui est écarté ne disparaît sans trace.*

## Ce que le TD demandait

Ce TD ajoute la normalisation, des règles d'exclusion documentées et testées, les tables articles_propres et rejets, un rapport de qualité quotidien et des contrôles qui alertent. Il complète aussi le contrat de données (schéma, fraîcheur, rétention, ce qu'on ne stocke pas) et commence la traçabilité.

| Attendu | Où le trouver | État |
|---|---|---|
| Normalisation | src/normalize.py et ses tests | fait |
| Règles d'exclusion | src/rules.py, R01 à R14, tests/test_rules.py | fait |
| Tables | migration 003, articles_propres et rejets | fait |
| Passage de nettoyage | src/clean.py, à 15 et 45 de chaque heure | fait |
| Rapport de qualité | src/report.py, rejets par règle et par source | fait |
| Contrôles et alerte | src/controls.py, six contrôles, webhook | fait |
| Documentation | docs/qualite.md, docs/donnees.md | fait |

*Tableau 1. Livrables du TD 4*

## Comment l'expliquer

| Règles | Ce qu'elles retirent |
|---|---|
| R01 à R03 | titre vide, encodage cassé, titre sans information |
| R04 à R07 | horoscope, jeux et concours, météo du jour, agendas |
| R08 | nécrologies, qui sont des données personnelles |
| R09 et R10 | contenu commercial, rubrique hors actualité |
| R11 et R12 | date dans le futur, article de plus de 48 h |
| R13 et R14 | doublon exact, doublon proche (Jaccard des titres à 0,8 ou plus) |

*Tableau 2. Les quatorze règles*

Une règle de filtrage se juge sur ce qu'elle a failli retirer à tort. C'est pour ça que docs/qualite.md montre, règle par règle, les faux positifs relevés à la main, et que les tests figent les cas limites. Rien n'est effacé. Un article écarté part dans rejets avec l'identifiant de sa règle, et d'un titre de l'édition on remonte jusqu'à la source et à la réponse brute.

Six contrôles tournent après chaque passage. Ils vérifient qu'aucune date n'est future, qu'aucun titre n'est vide, qu'aucune source ne dépasse 80 % de rejet, que le dernier article a moins de 2 h, qu'aucune source ne dort et que les dates estimées restent sous 20 %. Un contrôle qui passe au rouge alerte une seule fois, pas à chaque passage. Au premier passage réel, 3 372 articles ont été gardés sur 5 939 entrants.

> **Pourquoi pas Great Expectations ?** C'est une dépendance et un service de plus sur une machine à budget zéro. Six requêtes SQL lisibles font le même travail et s'affichent telles quelles dans Grafana.

## Écarts

Aucun. L'alerte qualité a sonné une fois, comme le TD l'exige, lors des essais du 28/11 consignés dans docs/journal.md.
