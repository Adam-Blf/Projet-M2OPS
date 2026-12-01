# TD 3. Collecter les flux

Séance du 30 novembre 2026, compétences C7.3. Version PDF : [td03-collecte.pdf](td03-collecte.pdf).

*La collecte tourne seule toutes les 30 minutes, ne crée aucun doublon et sait dire, source par source, ce qui marche.*

## Ce que le TD demandait

Il fallait une migration sources, le stockage brut, un début de dictionnaire de données, un collecteur avec journaux, compteurs et reprise, son orchestration en code, puis deux tests précis. Le premier fait tomber une source, le second passe deux fois sur les mêmes flux et vérifie qu'aucun doublon n'apparaît.

| Attendu | Où le trouver | État |
|---|---|---|
| Schéma versionné | migrations 001, 002, 007 et 008, appliquées par src/migrate.py | fait |
| Collecteur | src/collect.py, src/reader.py, src/sources_state.py | fait |
| Journaux et compteurs | data/logs, tables collectes et passages | fait |
| Reprise | ETag, Last-Modified, réponse brute gardée dans data/raw | fait |
| Orchestration | terraform/cronjobs.tf, collecte toutes les 30 min | fait |
| Test source en panne | tests/test_collect.py, tests/test_secours.py | fait |
| Test zéro doublon | tests/test_db.py, sur vrai PostgreSQL | fait |
| Dictionnaire | docs/donnees.md, docs/tables-sources-passages.md | fait |

*Tableau 1. Livrables du TD 3*

## Comment l'expliquer

Toutes les 30 minutes, le collecteur lit les 168 sources principales en 60 à 95 secondes. Pour chacune il vérifie robots.txt, demande le flux avec les en-têtes conditionnels (une réponse 304 ne coûte rien à l'éditeur), sauvegarde la réponse brute compressée, extrait les articles et les insère avec une clé d'unicité sur l'URL canonique. Le zéro doublon vient de la base, pas d'une précaution dans le code, ce qui le rend vrai même si deux passages se chevauchent.

Une source qui échoue trois fois de suite est mise en sommeil, et sa source de secours prend le relais. Son état vit dans la table sources. Chaque exécution laisse en plus une ligne dans passages, avec un statut ok, partiel ou échec, que le tableau de bord affiche depuis le 01/12.

Deux requêtes à montrer :

```
SELECT nom, derniere_reussite, echecs_consecutifs, en_sommeil_depuis
FROM sources ORDER BY echecs_consecutifs DESC;

SELECT debut, statut, sources_ok, sources_erreur, articles_ajoutes
FROM passages WHERE tache = 'collecte' ORDER BY debut DESC LIMIT 5;
```

> **Et si un éditeur coupe son flux ?** Trois échecs, le sommeil, puis la source de secours. Si tout tombe, l'alerte « aucune collecte réussie depuis 2 h » sonne (TD 8).

## Écarts

Aucun. La table passages vient de la branche d'Emilien. Elle arrivait avec sa propre version de la table sources, en doublon de la migration 002. À la fusion du 01/12, nous avons gardé une seule écriture de sources et passé passages en migration 008, avec ses tests sur la base partagée.
