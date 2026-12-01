# TD 6. Évaluer, versionner, déployer le modèle (MLOps 2)

Séance du 1er décembre 2026, après-midi, compétences C7.4, syllabus 2.4 et 4.2 à 4.6. Version PDF : [td06-evaluation.pdf](td06-evaluation.pdf).

*Un changement de paramètres est évalué par la CI, promu s'il tient ses seuils, et un retour arrière tient en une commande.*

## Ce que le TD demandait

Il faut une évaluation automatique avec seuils, un échantillon relu et enregistré, une règle de dérive vérifiée à chaque run, un registre de versions que le pipeline lit, une promotion par la CI, un retour arrière exécuté et une fiche modèle.

| Attendu | Où le trouver | État |
|---|---|---|
| Évaluation à seuils | src/evaluation.py, config/evaluation.yaml | fait |
| Relecture enregistrée | python -m src.registry relecture, table relectures | fait |
| Règle de dérive | config/evaluation.yaml, section derive | fait |
| Registre | src/registry.py, migration 005 | fait |
| Lecture de la version en service | src/matin.py lit le registre | fait |
| Promotion par la CI | étape src.eval_ci sur les vecteurs d'hier | fait |
| Retour arrière | python -m src.registry retour-arriere | fait |
| Fiche modèle | docs/fiche-modele.md, docs/mlops.md | fait |

*Tableau 1. Livrables du TD 6*

## Comment l'expliquer

| Mesure | Seuil | Pourquoi |
|---|---|---|
| silhouette | 0,20 au moins | en dessous, les thèmes ne sont plus séparés |
| part de bruit | 80 % au plus | au-delà, presque rien n'est regroupé |
| nombre de thèmes | 10 au moins | une journée de presse a au moins dix sujets |
| plus gros thème | 15 % au plus | pas de thème géant qui avale tout |

*Tableau 2. Les seuils de config/evaluation.yaml*

Chaque run reçoit un verdict ok, revue ou recale. La dérive se déclare quand la silhouette passe sous 0,25 deux runs de suite, ou quand le nombre de thèmes s'écarte de plus de 50 % de la moyenne des sept derniers runs. La relecture humaine tire dix articles et demande qu'au moins sept soient bien placés. C'est la seule mesure qui juge le sens des thèmes, et aucun outil ne la fera à notre place.

Une pull request qui touche config/clustering.yaml passe par la CI, qui regroupe un instantané des vecteurs d'hier (sans texte d'article) et compare aux seuils. Si c'est rouge, rien ne fusionne. Si c'est vert, l'image part et le run du matin évalue en conditions réelles. Un candidat recalé ne remplace jamais la version en service, car src/matin.py lit toujours la production dans le registre et jamais le dernier run venu.

> **Ce qu'un incident nous a appris** Le 28/11, un test avait promu des paramètres factices et le regroupement suivant a échoué. L'édition est quand même parue sur le dernier bon run. Depuis, le registre refuse un jeu de paramètres incomplet, avec un test fusionné le 01/12.

Version en service, retour arrière, barrière de la CI :

```
python -m src.registry statut
python -m src.registry retour-arriere
python -m src.eval_ci tests/fixtures/eval/vecteurs-hier.npz
```

Le 01/12, la barrière de la CI donne une silhouette de 0,3317 et un plus gros thème à 1,5 % des articles. Le retour arrière a été joué de la v7 à la v6 puis de nouveau à la v7, sur de vrais articles.

La refonte du 01/12 sert de démonstration grandeur nature. La nouvelle configuration entre dans le registre comme candidate au prochain run, est évaluée contre les seuils, puis promue sans geste manuel si elle les tient.

## Ce qui reste

La relecture humaine n'a pas encore été faite sur un vrai run. C'est elle qui aurait vu les rubriques de faits divers, quand les seuils donnaient un verdict ok avec une silhouette de 0,35. Elle est à faire sur le premier run de la v1.3.0.
