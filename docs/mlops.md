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

### Des thèmes aux histoires (refonte du 01/12)

Sur les articles réels du 01/12, HDBSCAN seul fabriquait des rubriques : « accidents »,
« incendies », « viols » réunissaient des affaires sans lien, et la Coupe de France de
football côtoyait le XV de France. L'encodeur rapproche le genre, pas l'histoire. Trois
règles déterministes, dans `src/sujets.py` et `config/clustering.yaml` (section
`histoires`), corrigent sans changer de modèle ni d'algorithme :

| Étape | Règle | Mesure du 01/12 |
|---|---|---|
| découpage | deux articles d'un groupe restent ensemble s'ils partagent un nom propre non générique (cos ≥ 0,62) ou s'ils sont presque identiques (cos ≥ 0,85) | rugby sorti de la Coupe de France (5 titres à 0) |
| nom générique | un nom présent dans plus de 4 groupes (France, Paris) ne lie rien ; la fréquence seule ne suffit pas | « Sarkozy » (2 % des titres) restait coupé en 6 avant |
| rattachement | un article laissé au bruit rejoint l'histoire dont il partage un nom propre (cos ≥ 0,60) | procès Sarkozy : 71 titres sur 74 regroupés, contre 23 |
| rubrique | vote des rubriques RSS ramenées à huit, sinon centre de rubrique appris sur les articles étiquetés du jour | environ 32 histoires sur 40 bien classées |

Essais écartés, même jour : HDBSCAN `leaf` (51 titres Sarkozy sur 74 au bruit) et
l'encodeur `paraphrase-multilingual-mpnet-base-v2` (70 min de vectorisation contre 6 pour
MiniLM, sur 2 353 articles, pour le même nombre d'histoires). Pas de LLM : le TD 5 demande un
seul modèle, un seul algorithme, des paramètres dans un fichier, et le TD 1 range le résumé
par LLM hors du sujet. Le nom d'un sujet est le titre de l'article le plus proche de son
centre ; son résumé est fait d'extraits RSS (`src/resume.py`).

Limite connue : l'instantané de la CI (`src/eval_ci.py`) ne contient que des vecteurs, sans
titres ; il évalue HDBSCAN, pas le découpage par noms propres. La relecture humaine reste le
seul juge du sens.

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
- les noms perdaient leurs accents (`legislatives`) : la clé sans accents servait aussi au
  nommage. Corrigé au TD 6 : on compte sur la clé, on affiche la forme d'origine la plus
  fréquente (« législatives »).

## Évaluer, versionner, déployer (TD 6)

### Le circuit d'un changement de paramètres

```mermaid
flowchart LR
  PR["PR qui change<br/>config/clustering.yaml"] --> CI["CI : tests, puis eval_ci<br/>sur les vecteurs d'hier"]
  CI -->|recalée| X["CI rouge, pas de merge"]
  CI -->|ok| M["merge sur main<br/>image publiée"]
  M --> C["premier run : version inscrite<br/>« candidat »"]
  C --> E["évaluation sur les données du jour<br/>config/evaluation.yaml"]
  E -->|ok ou revue| P["promue « production »<br/>journalisée"]
  E -->|recalée| R["« recalee », la production<br/>précédente continue"]
```

Aucun geste manuel : changer un paramètre, c'est une PR. La CI la juge sur les données
d'hier, le merge publie l'image, et le pipeline promeut ou recale la nouvelle version sur les
données du jour.

### Le registre

| Table | Rôle |
|---|---|
| `versions_modele` | une ligne par jeu de paramètres (hash), statut `candidat`, `production`, `retiree` ou `recalee` ; une seule `production`, tenu par un index unique |
| `registre_evenements` | inscription, promotion, retour arrière, recalage : qui, quand, depuis quelle version, pourquoi |
| `runs.version_modele`, `runs.verdict`, `runs.motifs` | la version et le verdict de chaque run |
| `relectures` | les relectures humaines d'échantillons |

« Quelle version tourne ce matin, et avec quels paramètres ? » :

```sql
SELECT version, parametres, promue_le, par_qui FROM versions_modele WHERE statut = 'production';
```

Le pipeline lit cette version au démarrage : `config/clustering.yaml` n'est qu'une
proposition, c'est le registre qui fait foi.

### Retour arrière

```bash
python -m src.registry statut
python -m src.registry retour-arriere --par adam --motif "themes absurdes depuis la v7"
python -m src.registry promouvoir 7 --par adam --motif "retour a l'actuelle"   # aller-retour
```

**Exécuté le 2026-11-28** sur la base de test, avec les vrais articles :

| Heure | Action | Version | Par |
|---|---|---|---|
| 13:04 | promotion automatique (run ok) | v6, `min_cluster_size=5` | pipeline |
| 13:05 | promotion automatique d'un candidat (run ok) | v7, `min_cluster_size=6` | pipeline |
| 13:05 | retour arrière | v7 vers v6 | adam |
| 13:05 | run suivant : le pipeline tourne bien avec v6 | v6 | pipeline |
| 13:05 | retour à l'actuelle | v6 vers v7 | adam |

Observé au passage : après le retour arrière, l'image qui porte encore la configuration v7
ne la repromeut pas toute seule. Une version retirée ne redevient pas candidate.

### Verdicts sur les runs

| Verdict | Quand | Effet |
|---|---|---|
| `ok` | tous les seuils tiennent | thèmes stockés ; un candidat est promu |
| `revue` | seuils tenus, mais une dérive dure deux runs | thèmes stockés, quelqu'un doit regarder |
| `recale` | un seuil franchi | thèmes **non** stockés (ceux du dernier bon run restent) ; un candidat est recalé |

### L'instantané de la CI

`tests/fixtures/eval/vecteurs-hier.npz` : 2 195 vecteurs en float16, 1,5 Mo, sans aucun texte.
À régénérer quand le modèle change, ou une fois par semaine pour suivre l'actualité :
`python -m src.eval_ci --export tests/fixtures/eval/vecteurs-hier.npz`.

La fiche modèle : [fiche-modele.md](fiche-modele.md).
