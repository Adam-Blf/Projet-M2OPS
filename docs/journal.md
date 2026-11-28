# Journal de bord

Une entrée par incident ou par geste d'exploitation : date, ce qui s'est passé, ce qu'on a
fait, ce qu'on a changé. La plus récente en haut.

## 2026-11-28 - Premier enchaînement complet, sur la base de démonstration

- **Ce qui s'est passé** : collecte (168 sources, 57 s, 1 121 articles nouveaux), nettoyage
  (1 145 entrés, 993 gardés), puis `python -m src.matin --hors-horaire` : édition publiée,
  30 thèmes, 2 770 articles couverts. Servie par nginx en lecture seule : `index.html`,
  `edition.json` et `archives.html` répondent 200.
- **Incident 1** : une édition a d'abord affiché des titres de test (source « Test »).
  Cause : des tests avaient écrit leurs runs dans la base partagée, et l'édition prenait le
  dernier run, quel qu'il soit.
- **Ce qu'on a changé** : l'édition ne lit plus que les runs de la version en production ;
  les tests locaux tournent sur une base à part (`m2ops_test`), comme dans la CI.
- **Incident 2** : le regroupement a échoué (`KeyError: 'embeddings'`), un test avait promu
  des paramètres factices. L'édition est quand même parue sur le dernier bon run, comme
  prévu. Le registre refuse désormais un jeu de paramètres incomplet.
- **Durées** : regroupement 12 s (vecteurs en cache), édition 0,1 s, publication 0,02 s.

**À faire pour la mise en service réelle** : déployer sur la machine d'Emilien
(`bin/tf apply`), puis noter ici la première édition de 7 h.
