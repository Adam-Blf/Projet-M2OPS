# TD 1. Cadrage et bornage

Séance du 13 novembre 2026, compétences C7.1. Version PDF : [td01-cadrage.pdf](td01-cadrage.pdf).

*Avant d'écrire une ligne de code, nous avons fixé ce que la gazette lit, ce qu'elle a le droit d'en garder et l'architecture qui la portera.*

## Ce que le TD demandait

La première séance ne fait rien tourner. Elle demande une équipe inscrite avec son dépôt, une liste de sources vérifiée à la main dans sources.csv (au moins quatre titres de presse régionale et quatre de presse nationale), une note de cadrage d'une page et un schéma des six boîtes du pipeline. La note est la première chose que la grille regarde, au titre de la veille technologique (C7.1).

| Attendu | Où le trouver | État |
|---|---|---|
| Équipe et dépôt liés | plateforme du cours, équipe Adam-Emilien | fait |
| sources.csv | 190 sources, dont 168 principales et 22 de secours | fait |
| Note de cadrage | docs/cadrage.md | fait |
| Schéma d'architecture | docs/architecture.md, en Mermaid | fait |

*Tableau 1. Livrables du TD 1*

## Comment l'expliquer

Le besoin tient en une phrase. Chaque matin à 7 h, une page dit de quoi parle la presse française, thème par thème, avec trois à cinq titres de sources différentes et le lien vers l'article d'origine. Nous ne gardons jamais le texte intégral, seulement le titre, un extrait de 200 caractères au plus, le lien et la date.

Toutes les sources sont lues par leur flux RSS public. C'est ce que les éditeurs laissent lire aux machines, c'est stable, et le collecteur s'annonce avec un User-Agent qui nomme le projet et respecte robots.txt. La liste couvre les 101 départements et tout l'éventail politique. Ce dernier point a été tranché le 28/11, après une première version qui écartait l'extrême droite. Un radar éditorial qui choisit ce dont la presse a le droit de parler n'est plus un radar.

Côté outils, nous avons retenu Python 3.12, PostgreSQL 16, Docker, des CronJobs k3s et Terraform. Deux choix du cadrage ont bougé ensuite, sur mesure. TF-IDF et KMeans ont cédé la place à des embeddings et HDBSCAN au TD 5, et MLflow a été remplacé par une table runs. Les deux révisions sont écrites dans la note, colonne Révisé.

## Questions probables du jury

> **Pourquoi autant de sources ?** La couverture territoriale et l'équilibre politique sont des critères de qualité du radar. Le volume n'est qu'une conséquence. Le collecteur lit les 168 sources en une minute environ, la charge reste faible.

> **Qu'avez-vous écarté ?** SQLite (pas de rôle en lecture seule pour Grafana), MLflow (un service de plus à faire tourner), KMeans (nombre de thèmes imposé) et Azure en premier choix. La table des alternatives de la note dit pourquoi pour chacun.

## Écarts

Aucun. Un titre de section collé à la ligne précédente dans la note a été corrigé à la fusion du 01/12.
