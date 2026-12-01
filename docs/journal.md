# Journal de bord

Une entrée par incident ou par geste d'exploitation : date, ce qui s'est passé, ce qu'on a
fait, ce qu'on a changé. La plus récente en haut.

## 2026-12-01 - Collecte et nettoyage en erreur après le déploiement

- **Ce qui s'est passé** : après `bin/tf apply`, les jobs `collector` et `clean` tombent en
  `Error` : « column url_flux of relation sources does not exist », puis « column actif does
  not exist ».
- **Cause** : la base de production a été créée par la V1, dont la table `sources` avait
  d'autres colonnes (`url`, `statut`, `dernier_passage`). La migration 002 fait
  `CREATE TABLE IF NOT EXISTS` : elle a été sautée sans erreur, puis marquée appliquée.
- **Ce qu'on a changé** : migration `009_sources_depuis_v1.sql`, qui ajoute les colonnes de
  002, reprend `url`, `dernier_succes` et `erreur` de la V1 et lève le `NOT NULL` des
  colonnes V1. Rien n'est supprimé. Test `tests/test_migration_v1.py`, qui rejoue le schéma
  exact de la production : rouge sans la 009, vert avec. Les jobs tirent `:main` à chaque
  passage, la migration s'applique d'elle-même à la collecte suivante.

## 2026-12-01 - Premier déploiement de la v1.2.0 : Grafana ne démarre pas

- **Ce qui s'est passé** : Emilien lance `bin/tf apply` sur `servemilien`. Les CronJobs
  `clean`, `matin` et `backup`, Prometheus et node-exporter arrivent, la collecte passe toutes
  les 30 min sur l'image `main`. Grafana tombe en `Error` au démarrage.
- **Cause** : `ALERT_WEBHOOK_URL` est vide dans `.env`. Le contact point Discord provisionné
  n'a donc pas d'URL, Grafana refuse le fichier d'alertes et arrête tout son provisioning.
- **Ce qu'on a changé** : le point de contact sort de `alerting.yaml`. `terraform/grafana.tf`
  choisit `contact-discord.yaml` si l'URL est renseignée, sinon `contact-aucun.yaml`, qui
  supprime l'ancien contact point de la base Grafana et remet les politiques par défaut.
  Sans URL, les alertes se lisent dans Grafana (Alerting, Alert rules).
- **Aussi relevé** : l'édition répond 404 tant que le premier `matin` n'a pas tourné (6 h 50),
  sa sonde de disponibilité vise `/index.html`. Attendu, pas un incident.

## 2026-11-28 - Supervision (TD 8) : tableau de bord, alertes, sauvegarde

- **Tableau de bord** : Grafana provisionné en local (base réelle), la page « La gazette,
  supervision » charge ses 31 panneaux. Sources sur 24 h, rejets par règle, modèle sur
  30 jours, machine (CPU, mémoire, disque via node-exporter), sécurité.
- **Alertes prouvées** : Grafana branché sur une base vide ; les règles « édition non
  publiée » et « collecte en panne » passent en `firing` ; le message arrive sur le webhook
  local. Base rebranchée, les deux `resolved` arrivent environ 1 min 45 plus tard. La règle
  « modèle recalé » reste `inactive` (aucun run recalé), comme attendu.
- **Sauvegarde et restauration prouvées** : `scripts/sauvegarde.sh` via `pg_dump --clean`
  (9,2 Mo). Test de bout en bout sur la base de test : 336 lignes `collectes`, table
  supprimée (0), restauration, le compte revient à 336. Procédure dans `docs/runbook.md`.
- **Accès serveur** : compte `adam` sur `servemilien` par Tailscale (SSH, clé personnelle),
  projet en lecture seule. Relevé matériel noté dans `docs/infra.md` (i5-6400, 7,7 Gio,
  908 Go). Le déploiement reste à lancer par Emilien (`bin/tf apply`, état Terraform à lui).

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
