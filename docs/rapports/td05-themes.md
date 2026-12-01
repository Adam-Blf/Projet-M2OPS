# TD 5. Regrouper par thèmes (MLOps 1)

Séance du 1er décembre 2026, matin, compétences C7.4, syllabus 4.1 et 4.3. Version PDF : [td05-themes.pdf](td05-themes.pdf).

*Un script reproductible range les articles des dernières 24 h en thèmes, et chaque run laisse assez de traces pour être rejoué.*

## Ce que le TD demandait

Le TD attend un module d'embeddings avec cache, un regroupement et un nommage paramétrés par fichier, les tables themes et articles_themes, le traçage des runs et docs/mlops.md. Il faut pouvoir dire quel run a produit les thèmes qui sont en base.

| Attendu | Où le trouver | État |
|---|---|---|
| Embeddings avec cache | src/embeddings.py, table embeddings | fait |
| Regroupement et nommage | src/themes.py, src/themes_run.py, config/clustering.yaml | fait |
| Tables | migration 004, runs, embeddings, themes, articles_themes | fait |
| Traçage des runs | table runs (entrée, paramètres, métriques, artefacts) | fait |
| Documentation | docs/mlops.md | fait |

*Tableau 1. Livrables du TD 5*

## Comment l'expliquer

Le titre et l'extrait de chaque article passent dans le modèle paraphrase-multilingual-MiniLM-L12-v2, en 384 dimensions, sur CPU grâce à fastembed. Un vecteur calculé n'est jamais recalculé, et le cache fait tomber un run de 2 min 16 à 11 secondes.

HDBSCAN regroupe ensuite ces vecteurs en distance cosinus, avec au moins cinq articles par thème. Il ne fixe pas le nombre de thèmes à l'avance et préfère laisser un article seul plutôt que de le coller à un sujet qui n'est pas le sien. Chaque thème reçoit un nom fait de ses mots les plus distinctifs (c-TF-IDF).

Le run écrit sa ligne dans runs avec l'empreinte sha256 des articles en entrée, ses paramètres, ses métriques et ses artefacts, puis chaque thème garde son run_id. Même entrée et même configuration redonnent les mêmes thèmes.

| silhouette HDBSCAN | silhouette KMeans | run avec cache | dimensions |
|---|---|---|---|
| 0,34 | 0,07 | 11 s | 384 |

Cette mesure a fait réviser le cadrage. KMeans imposait un nombre de thèmes et mélangeait les sujets. Quant à MLflow, la table runs donne la même traçabilité sans serveur à héberger, et Grafana la lit directement.

Lancer un run et le retrouver :

```
python -m src.themes_run

SELECT run_id, debut, n_articles, hash_entree,
       metriques->>'silhouette' AS silhouette
FROM runs WHERE etape = 'themes' ORDER BY debut DESC LIMIT 3;
```

## Écarts

Aucun.
