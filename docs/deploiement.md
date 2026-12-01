# Déploiement sur servemilien

À lancer par Emilien, sur `servemilien`, depuis son compte (il détient le kubeconfig de
k3s et l'état Terraform). Tout le reste est décrit dans `terraform/` : aucune ressource ne
se crée à la main, sauf les dossiers de données ci-dessous.

## Une fois : les dossiers de données

```bash
sudo install -d -o 1000 -g 1000 /srv/appdata/m2ops/data/metrics  # fichiers .prom des jobs
sudo install -d -o 65534 -g 65534 /srv/appdata/m2ops/prometheus  # metriques, 15 jours
```

`postgres/`, `data/` et `grafana/` existent déjà depuis le TD 3.

## À chaque version

```bash
cd ~/cours/mon-projet
git fetch origin && git checkout main && git pull --ff-only
grep -q '^ALERT_WEBHOOK_URL=' .env || echo 'ajouter ALERT_WEBHOOK_URL dans .env'
bin/tf init -upgrade
bin/tf plan -out=plan.tfplan    # relire : rien ne doit etre detruit sans raison
bin/tf apply plan.tfplan
rm plan.tfplan
```

L'image de l'application est publiée par la CI sur `ghcr.io` à chaque fusion dans `main`.

## Vérifier

```bash
kubectl -n m2ops get cronjobs,deploy,pods
kubectl -n m2ops create job --from=cronjob/collector collect-verif
kubectl -n m2ops logs -f job/collect-verif | tail -1    # run_end, statuts par source
kubectl -n m2ops create job --from=cronjob/clean clean-verif
```

Puis ouvrir Grafana (`http://servemilien:30300`) : le tableau de bord « La gazette,
supervision » s'ouvre à l'accueil, la ligne « Les sources » se remplit, la ligne « La
machine » montre le CPU, la mémoire et le disque. L'édition publique est sur
`https://servemilien.tail1431b2.ts.net:8443/` (HTTPS, certificat Tailscale, réseau Tailscale seulement), la première sort le lendemain à 6 h 50.

## Revenir en arrière

```bash
git checkout v<version précédente>
bin/tf plan -out=plan.tfplan && bin/tf apply plan.tfplan
```

Le modèle a son propre retour arrière : `docs/runbook.md`, fiche 3.
