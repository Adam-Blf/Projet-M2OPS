# Les tables `sources` et `passages` (TD 3)

Deux tables disent si la collecte fait son travail, sans ouvrir les journaux :

| Table | Une ligne par | Qui l'écrit | Migration |
|---|---|---|---|
| `sources` | titre de `sources.csv` | `src/sources_state.py`, appelé par `src/collect.py` | `migrations/002_sources.sql` |
| `collectes` | source et passage de collecte | `collect._record_collecte` | `migrations/007_collectes.sql` |
| `passages` | exécution de la collecte ou de la purge | `storage.start_passage` / `finish_passage` | `migrations/008_passages.sql` |

## `sources` : l'état de chaque flux

Tenue à jour à chaque passage : dernière réussite, échecs consécutifs, dernière erreur,
en-têtes conditionnels (`etag`, `last_modified`) et mise en sommeil. Une source passe en
sommeil après une série d'échecs consécutifs (`sources_state.apply_outcome`) et le
collecteur la saute tant qu'elle dort. En `--dry-run`, le même état vit dans
`data/state/*.json`.

## `passages` : l'historique des exécutions

Une ligne s'ouvre au début de la collecte ou de la purge avec `statut = 'en_cours'`, puis
se ferme avec `ok`, `partiel` ou `echec`, la durée et les compteurs.

Le statut d'une collecte vient de `collect.statut_passage` :

| Cas | Statut |
|---|---|
| toutes les sources ont répondu (`ok` ou `not_modified`) | `ok` |
| aucune n'a répondu | `echec` |
| entre les deux | `partiel` |

Une source ignorée (robots.txt) ou endormie compte comme un échec : la gazette n'a pas ses
articles.

La purge (`src/purge.py`) trace aussi son passage (`articles_supprimes`, `details.jours`),
sauf en `--dry-run` ou `--no-db`. Une ligne `en_cours` qui ne se ferme jamais signale un
processus tué en route. `passages` n'est pas purgée : deux lignes par jour.

## Requêtes utiles

```sql
-- les 7 derniers jours de collecte
SELECT debut::date, statut, sources_ok, sources_erreur, articles_ajoutes, duree_s
FROM passages WHERE tache = 'collecte' AND debut > now() - interval '7 days'
ORDER BY debut DESC;

-- les sources en difficulte
SELECT nom, echecs_consecutifs, derniere_erreur, en_sommeil_depuis
FROM sources WHERE echecs_consecutifs > 0 ORDER BY echecs_consecutifs DESC;
```

## Tests

- `tests/test_collect.py::test_statut_passage` : le calcul du statut, sans base.
- `tests/test_passages.py` : ouverture et fermeture d'un passage, purge tracée, purge à
  blanc non tracée, sur la base PostgreSQL de la CI (sautés sans `POSTGRES_HOST`).

## Historique

La table `passages` vient de la branche `dev_emilien` (30/11). À la fusion, son schéma est
passé dans une migration versionnée, et l'écriture de `sources` est restée celle de
`src/sources_state.py`, déjà en place sur `main` : une seule source de vérité par table.

La base de production, créée par la V1, gardait l'ancienne table `sources` : la migration
`009_sources_depuis_v1.sql` la remet au schéma de 002 sans rien supprimer (incident du
01/12, `docs/journal.md`).
