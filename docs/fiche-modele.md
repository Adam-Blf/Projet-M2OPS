# Fiche modèle : les thèmes du jour

## Ce que le modèle fait

Il regroupe les articles de presse française des dernières 24 heures en thèmes, et nomme
chaque thème par ses mots les plus distinctifs. Il ne résume pas, ne génère aucun texte, ne
classe pas dans des catégories fixées à l'avance.

| | |
|---|---|
| Encodeur | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, 384 dimensions, via fastembed (ONNX, CPU) |
| Regroupement | HDBSCAN, distance cosinus, `min_cluster_size=5`, `min_samples=2` |
| Nommage | c-TF-IDF sur les titres, 4 mots-clés, les 3 premiers forment le nom |
| Paramètres | `config/clustering.yaml`, version en service dans le registre `versions_modele` |
| Pas d'entraînement | l'encodeur est pré-entraîné et figé, aucun fine-tuning |

## Les données

- **Entrée** : titre et extrait (200 caractères au plus) des articles propres des dernières
  24 h, après les 14 règles d'exclusion du TD 4. Environ 1 700 à 2 200 articles par jour, de
  190 sources françaises (nationales de tout bord, régionales de tous les départements).
- **Jamais** : le texte intégral, les auteurs, aucune donnée personnelle.
- **Instantané de la CI** : les vecteurs d'hier seulement, sans texte
  (`tests/fixtures/eval/vecteurs-hier.npz`).

## Les métriques, et leurs seuils

Sans vérité terrain, le regroupement est jugé sur des métriques internes
(`config/evaluation.yaml`) :

| Métrique | Seuil de recalage | Valeur typique (28/11/2026) |
|---|---|---|
| Silhouette (cosinus, hors bruit) | < 0,20 | 0,33 |
| Part de bruit | > 80 % | 60 à 65 % |
| Nombre de thèmes | < 10 | 58 à 84 |
| Part du plus gros thème | > 15 % | 1,5 % |

**Dérive** (verdict « revue ») : silhouette sous 0,25 deux runs de suite, ou nombre de thèmes
à plus de 50 % de la moyenne des sept derniers runs deux runs de suite.

**Relecture humaine** : dix articles tirés au hasard d'un run, jugés bien ou mal placés,
enregistrés dans la table `relectures` (`python -m src.registry relecture <run_id>`). Seuil
indicatif : 7 sur 10.

## Limites connues

- **Deux tiers des articles hors thème.** Une journée de presse est faite surtout d'articles
  uniques (faits divers locaux, chroniques). Ils restent dans l'édition, en « autres titres ».
- **Thèmes mêlés.** Deux petits sujets qui partagent des mots d'actualité locale peuvent
  fusionner (observé : Teddy Riner et une affaire de prisons à Béziers, 28/11).
- **Noms par mots-clés.** « Bardella jordan marine » est juste mais pas une phrase ; aucun
  LLM n'est utilisé pour reformuler, par choix (coût, non-déterminisme).
- **Titres courts.** L'encodeur voit un titre et un extrait de 200 caractères au plus : deux
  titres sur des sujets proches mais distincts peuvent se rapprocher.
- **Biais de volume.** Un sujet repris par beaucoup de titres régionaux d'un même groupe pèse
  plus, même après le dédoublonnage du TD 4.

## Qui décide d'une promotion

- **Automatiquement** : une configuration nouvelle (fusionnée sur `main`, donc publiée dans
  l'image) est inscrite comme candidate au premier run, évaluée sur les données du jour, et
  promue si elle passe les seuils. Sinon elle est recalée et la version en production continue.
- **Avant cela, la CI** : la PR qui change `config/clustering.yaml` est évaluée sur
  l'instantané d'hier ; une configuration recalée rend la CI rouge.
- **À la main** : Adam ou Emilien, par `python -m src.registry promouvoir` ou
  `retour-arriere`, avec un motif obligatoire, journalisé dans `registre_evenements`.
