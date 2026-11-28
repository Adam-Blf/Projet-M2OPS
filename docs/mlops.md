# MLOps : les thèmes du jour

Où regarder, quoi lire, et pourquoi ces choix. Complété à chaque TD (5 : regrouper, 6 :
évaluer, versionner, déployer).

## La chaîne (TD 5)

```mermaid
flowchart LR
  P["articles_propres<br/>dernières 24 h"] --> E["embeddings<br/>MiniLM multilingue, cache en base"]
  E --> H["HDBSCAN<br/>distance cosinus"]
  H --> N["nommage<br/>c-TF-IDF"]
  N --> T["themes + articles_themes"]
  H --> M["métriques"]
  M --> R["runs<br/>données, paramètres, métriques, artefacts"]
  T --> R
```

| Étape | Code | Choix | Pourquoi |
|---|---|---|---|
| Vecteurs | `src/embeddings.py` | `paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions) via fastembed (ONNX) | multilingue et français correct, CPU seulement, sans PyTorch dans l'image |
| Cache | table `embeddings` | un vecteur par (article, modèle), jamais recalculé | 2 min 16 au premier run sur 2 221 articles, 11 s au suivant |
| Regroupement | `src/themes.py` | HDBSCAN, `min_cluster_size=5`, `min_samples=2` | trouve seul le nombre de thèmes, qui change chaque jour, et range les articles isolés dans le bruit |
| Nommage | `src/themes.py` | c-TF-IDF, 4 mots-clés, les 3 premiers font le nom | les mots qui distinguent un thème des autres, pas les plus fréquents |
| Paramètres | `config/clustering.yaml` | tout ce qui se règle, rien en dur | changer un paramètre est une PR (circuit du TD 6) |

### Les trois approches, comparées sur de vrais articles

Mesuré le 2026-11-28 sur les 2 193 articles propres des dernières 24 h :

| Approche | Thèmes | Bruit | Taille médiane | Silhouette | Verdict |
|---|---|---|---|---|---|
| KMeans, k = 40 | 40 | 0 % | 54 | 0,07 | force chaque article dans un thème, coupe les sujets au hasard |
| KMeans, k = 80 | 80 | 0 % | 26 | 0,08 | idem, et k change d'un jour à l'autre |
| Agglomératif, seuil cosinus 0,45 | 1 121 | 0 % | 1 | 0,17 | presque un thème par article |
| HDBSCAN, `min_cluster_size=5` | 41 | 80 % | 8 | 0,40 | thèmes nets mais trop de bruit |
| **HDBSCAN, 5 et `min_samples=2`** | **78** | **66 %** | **8** | **0,31** | **retenu** : thèmes lisibles, bruit assumé |

**Le bruit est assumé.** Les deux tiers des articles du jour ne forment pas de thème : un fait
divers local, une chronique, un portrait. Ce n'est pas un défaut du regroupement, c'est la
nature de la presse. L'édition garde ces articles dans une rubrique « autres titres ».

## Les runs

Chaque run de regroupement laisse une ligne dans la table `runs` :

| Colonne | Contenu |
|---|---|
| `run_id` | `themes-AAAAMMJJTHHMMSSZ` |
| `fenetre_debut`, `fenetre_fin`, `n_articles` | les données d'entrée |
| `hash_entree` | sha256 des (id, titre) en entrée : deux runs au même hash ont vu les mêmes données |
| `modele`, `modele_version` | le modèle d'embeddings et la version de fastembed |
| `code_version` | sha git de l'image (`GIT_SHA`) |
| `parametres` | le contenu de `config/clustering.yaml` au moment du run |
| `metriques` | nombre de thèmes, part de bruit, taille médiane et maximale, part du plus gros thème, silhouette, vecteurs calculés |
| `artefacts` | chemins de `data/runs/<run_id>/themes.json` (thèmes nommés) et `affectations.csv` |
| `statut`, `erreur` | `termine`, `echec` (avec l'erreur) |

**Quel run a produit les thèmes en base ?** `themes.run_id`. Par exemple :

```sql
SELECT r.run_id, r.debut, r.metriques->>'n_themes' AS themes, r.parametres->'hdbscan'
FROM runs r WHERE r.etape = 'themes' AND r.statut = 'termine' ORDER BY r.debut DESC LIMIT 5;

SELECT t.rang, t.nom, t.taille, t.mots_cles FROM themes t
WHERE t.run_id = (SELECT run_id FROM runs WHERE etape = 'themes' AND statut = 'termine'
                  ORDER BY debut DESC LIMIT 1)
ORDER BY t.rang;
```

**Table `runs` plutôt que MLflow.** MLflow fait la même traçabilité en dix lignes, mais il
faut un serveur de suivi de plus, avec sa base et son stockage d'artefacts, à faire tourner et
à sauvegarder sur la machine d'Emilien. La table `runs` vit dans la base déjà sauvegardée, se
lit en une requête SQL, et Grafana l'affiche sans connecteur. Alternatives écartées : MLflow
(service de plus), Weights & Biases (service externe, données hors de notre machine).

## Orchestration

CronJob `themes` à 6 h 50, après le nettoyage de 6 h 45 et avant l'édition de 7 h. Le modèle
est téléchargé une fois dans `data/models` (volume) : l'image reste en lecture seule.

## Premier run réel (2026-11-28)

`themes-20261128T070733Z` : 2 221 articles, 83 thèmes, 65 % de bruit, taille médiane 8,
plus gros thème 32 articles (1,4 %), silhouette 0,34.

| Rang | Taille | Thème | Mots-clés |
|---|---|---|---|
| 1 | 32 | Bardella jordan marine | bardella, jordan, marine, pen |
| 2 | 28 | Manifestation nantes manifestations | manifestation, nantes, mobilisation |
| 3 | 24 | Espagne législatives élections | espagne, legislatives, elections, droite |
| 4 | 22 | David Lisnard présidentielle | david, lisnard, presidentielle, edouard |
| 5 | 21 | Sofia Levski supporters | sofia, levski, supporters, match |
| 6 | 20 | Récession PIB trimestre | recession, pib, trimestre, france |
| 9 | 14 | Grippe progresse vaccination | grippe, progresse, vaccination, covid |
| 12 | 13 | SNCF trains arrêtés | sncf, trains, arretes, greve |

**Relecture à la main, ce qui va et ce qui coince** (matière du TD 6) :

- bon : les grands sujets politiques, sportifs et économiques ressortent nets ;
- absurde : « Riner teddy beziers » mêle Teddy Riner et une affaire de prisons à Béziers ;
  hypothèse, deux sujets courts partagent des mots de l'actualité locale d'Occitanie ;
- les noms gardent les accents perdus (`legislatives`) : la clé de comparaison sans accents
  sert aussi au nommage. À corriger au TD 6 en nommant avec les mots d'origine.
