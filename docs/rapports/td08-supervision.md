# TD 8. Surveiller et administrer

Séance du 18 janvier 2027 (livré en avance), compétences C8.1. Version PDF : [td08-supervision.pdf](td08-supervision.pdf).

*Un tableau de bord versionné, trois alertes qui ont déjà sonné et une sauvegarde restaurée pour de vrai.*

## Ce que le TD demandait

Il faut exposer les métriques de la gazette, de la machine et du modèle, provisionner le tableau de bord en code, écrire deux alertes avec destinataire et le runbook qui va avec, restaurer une sauvegarde, simuler une panne, justifier les limites de ressources et écrire les SLO.

| Attendu | Où le trouver | État |
|---|---|---|
| Tableau de bord en code | scripts/gen_dashboard.py, terraform/grafana/la-gazette.json | fait, 32 panneaux |
| Alertes | terraform/grafana/alerting.yaml, trois règles | fait |
| Runbook | docs/runbook.md, une fiche par alerte | fait |
| Sauvegarde | scripts/sauvegarde.sh, CronJob à 7 h 20, 14 gardées | fait |
| Restauration consignée | docs/journal.md, 28/11 | fait sur base de test |
| Panne simulée | docs/journal.md, 28/11 | fait en local |
| Limites justifiées | docs/infra.md | fait |
| SLO, sécurité, conformité | panneaux SLO, docs/securite.md | fait |

*Tableau 1. Livrables du TD 8*

## Comment l'expliquer

Le tableau de bord se lit de haut en bas. La première ligne parle de la gazette (édition du jour, heure de parution, SLO de publication avant 7 h 30 et de fraîcheur). Viennent ensuite les sources, avec depuis le 01/12 l'historique des passages de collecte et de purge, puis la machine et enfin le modèle sur 30 jours. Il se modifie dans git et jamais dans l'interface, sinon il dériverait sans que personne le voie.

Les trois alertes couvrent l'édition absente à 7 h 30, la collecte en panne depuis 2 h et le modèle recalé deux jours de suite. Chacune pointe vers sa fiche du runbook. Pour les prouver, nous avons branché Grafana sur une base vide. Les deux premières sont passées en alerte, le message est arrivé sur le webhook, puis la base rebranchée les a levées 1 min 45 plus tard.

La sauvegarde a été restaurée de bout en bout. Sur 336 lignes de la table collectes, nous avons supprimé la table, restauré le dump et retrouvé 336 lignes.

> **Pourquoi des fichiers .prom ?** Les étapes sont des jobs courts qui n'existent plus quand Prometheus passe. Le collecteur textfile garde leur dernière valeur entre deux exécutions.

## Ce qui reste

La panne simulée et la restauration ont été faites en local. Il faudra les rejouer en production. Depuis le 01/12, le point de contact Discord n'est provisionné que si ALERT_WEBHOOK_URL est renseigné, car sans URL Grafana refusait de démarrer. Tant que le webhook manque, les alertes se lisent dans Grafana. La sauvegarde, seul job sans limite mémoire, en a maintenant une de 256 Mio.
