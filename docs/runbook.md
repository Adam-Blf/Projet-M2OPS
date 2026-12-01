# Runbook

Une fiche par alerte de Grafana (`terraform/grafana/alerting.yaml`). Chaque alerte porte un
lien vers sa fiche. L'ordre est toujours le même : constater, rétablir le service du
lecteur, puis chercher la cause.

Toutes les commandes se lancent depuis la machine de production (`ssh adam@servemilien`),
namespace `m2ops`.

```bash
kubectl -n m2ops get cronjobs,jobs,pods     # vue d'ensemble
kubectl -n m2ops logs job/<nom>             # journal JSON d'une exécution
```

<a id="1-pas-dedition-publiee-a-7-h-30"></a>
## 1. Pas d'édition publiée à 7 h 30

**Ce que voit le lecteur** : la page d'accueil montre encore l'édition de la veille.

1. Regarder le dernier job `matin` :
   `kubectl -n m2ops get jobs -l app.kubernetes.io/name=matin --sort-by=.metadata.creationTimestamp`.
2. Lire son journal. Trois cas :
   - **édition refusée par les contrôles** (événement `edition_refusee`, avec ses motifs) :
     le contrôle a fait son travail. Ne pas forcer la publication. Si le motif est
     « trop peu d'articles », vérifier la collecte (fiche 2).
   - **échec du regroupement** (`matin_themes_echec`) : l'édition repart des thèmes de la
     dernière version en production. Si elle est quand même refusée, revenir à la version
     précédente du modèle (fiche 3), puis relancer.
   - **job absent ou tué** (dépassement de `active_deadline_seconds`, mémoire) : relancer.
3. Relancer à la main, hors horaire :
   `kubectl -n m2ops create job --from=cronjob/matin matin-manuel-$(date +%H%M)`.
   La publication tardive est notée dans la table `editions` et compte contre le SLO.
4. Écrire l'incident dans `docs/journal.md` : heure, cause, délai de rétablissement.

<a id="2-aucune-collecte-reussie-depuis-2-h"></a>
## 2. Aucune collecte réussie depuis 2 h

**Ce que voit le lecteur** : rien tout de suite. Le lendemain matin, une édition maigre ou
refusée.

1. Le CronJob tourne-t-il ? `kubectl -n m2ops get cronjob collector`. Si `SUSPEND` vaut
   `True`, le relancer : `kubectl -n m2ops patch cronjob collector -p '{"spec":{"suspend":false}}'`.
2. Le dernier job a-t-il échoué ? Lire son journal (`run_end` donne les statuts par source).
   - **toutes les sources en erreur** : c'est le réseau de la machine. Tester
     `curl -4 -sI https://www.lemonde.fr/rss/une.xml`.
   - **base injoignable** : `kubectl -n m2ops get pods -l app.kubernetes.io/name=postgres`, puis
     les journaux du pod PostgreSQL.
3. Lancer une collecte pour vérifier :
   `kubectl -n m2ops create job --from=cronjob/collector collect-manuel-$(date +%H%M)`.
4. Des sources endormies (3 échecs de suite) se voient dans le panneau « Sources » de
   Grafana. Une fois la cause corrigée, en réveiller une :
   `python -m src.sources_state --reveiller "Nom de la source"`.

<a id="3-modele-recale-ou-en-derive"></a>
## 3. Modèle recalé ou en dérive

**Ce que voit le lecteur** : rien, tant que la version en production tient. Les thèmes
peuvent vieillir.

1. État du registre : `python -m src.registry statut`. Les derniers verdicts et leurs motifs
   s'affichent aussi dans le tableau de bord (« Derniers verdicts »).
2. Si la version en production est elle-même en cause (thèmes absurdes à la relecture),
   revenir à la précédente :
   `python -m src.registry retour-arriere --par <prénom> --motif "<pourquoi>"`.
   Le retour est inscrit dans `registre_evenements`.
3. Si c'est l'actualité qui a changé (dérive réelle, un sujet unique domine), relire
   10 articles puis décider :
   `python -m src.registry relecture <run_id> --bien-places N --par <prénom>`,
   et promouvoir le candidat si la relecture est bonne :
   `python -m src.registry promouvoir <version> --par <prénom> --motif "<pourquoi>"`.
4. Seuils et règles : `config/evaluation.yaml`, justifiés dans `docs/fiche-modele.md`.

## Restaurer la base

Les sauvegardes sont dans `/srv/appdata/m2ops/backups` sur le serveur (`pg_dump --clean`
compressé, une par nuit à 7 h 20, les 14 dernières gardées). Pour revenir à la dernière :

```bash
cd ~/cours/mon-projet
dernier=$(ls -1t /srv/appdata/m2ops/backups/m2ops-*.sql.gz | head -1)
kubectl -n m2ops exec -i statefulset/postgres -- \
  sh -c 'gunzip | psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$dernier"
```

Le dump porte `--clean --if-exists` : il remet chaque table en place, même sur une base déjà
peuplée. Prouvé le 2026-11-28 (`docs/journal.md`) : dump, table supprimée, restauration, le
compte revient à l'identique.

## Tester les alertes

Une alerte qui ne s'est jamais déclenchée n'est pas prouvée. Le test du TD 8 est consigné
dans `docs/journal.md` : Grafana est branché sur une base vide, et les règles « édition » et
« collecte » doivent passer à l'état `Firing`.

Ce qu'on vérifie dépend du point de contact, choisi par `terraform/grafana.tf` :

- **`ALERT_WEBHOOK_URL` renseigné** (`contact-discord.yaml`) : le message arrive sur le
  salon Discord, puis le `resolved` quand la base revient.
- **`ALERT_WEBHOOK_URL` vide** (`contact-aucun.yaml`, cas en production depuis le 01/12) :
  aucun message ne part. On lit l'état dans Grafana, Alerting puis Alert rules. Un contact
  point Discord sans URL empêchait Grafana de démarrer, d'où ce mode.
