# La pipeline M2Ops de bout en bout

Résumé de tout le chemin, du code écrit sur une branche jusqu'aux articles
visibles dans Grafana. État au 23/11/2026.

Légende : ✅ en service · 🟡 prêt, pas encore en production · ⏳ à venir

---

## Vue d'ensemble

```
 ① LE CODE                    ② LA CI (GitHub)                      ③ LE DÉPLOIEMENT
 ─────────                    ───────────────                      ─────────────────
 dev_emilien                  à chaque push :                       bin/tf apply (Terraform)
   │ git push ──────────────► lint → tests (+ base PG jetable)        │
   │                           → build → publication                  ▼
   │                                  │                              k3s, namespace m2ops
   │ git sync-gitlab                  ▼                              ├─ Secret m2ops-db
   ▼                          ghcr.io/adam-blf/projet-m2ops           ├─ PostgreSQL (StatefulSet)
 copie GitLab                 (:sha, :date-sha, :dev_emilien)         ├─ CronJob collector (7 h)
 (main + dev_emilien)                                                 ├─ CronJob purge (7 h 30)
                                                                      └─ Grafana (port 30300)

 ④ CHAQUE MATIN (sans personne)                                    ⑤ L'OBSERVATION
 ─────────────────────────────                                     ───────────────
 7 h 00  collector ──► 5 flux RSS ──► articles_bruts               Grafana (lecture seule,
                                 ├──► sources      🟡               rôle grafana_ro)
                                 ├──► passages     🟡                 ├─ articles, volumes,
                                 └──► data/raw/*.xml.gz + logs        │  fraîcheur par source
 7 h 30  purge ──► supprime > 7 jours (base, bruts, logs)             └─ état des sources,
                 └──► passages     🟡                                    passages ⏳
```

---

## ① Le code

| Élément | Rôle |
|---|---|
| `src/collect.py` | collecte des flux |
| `src/purge.py` | suppression des données de plus de 7 jours |
| `src/storage.py` | tout l'accès à PostgreSQL (schéma, insertions) |
| `src/reader.py` | lecture de `sources.csv` et parsing des flux |
| `sources.csv` | les 85 sources candidates (5 actives aujourd'hui) |
| `tests/` | 21 tests (dont 7 sur une vraie base) |
| `Dockerfile` | l'image : Python 3.12, utilisateur non root (UID 1000) |
| `terraform/` | toute l'infrastructure k3s décrite en code |

Branche de travail : `dev_emilien`. `main` reçoit les changements par PR,
après relecture d'Adam.

---

## ② La CI : GitHub Actions ✅

Fichier : `.github/workflows/ci.yml` (fiche détaillée : `docs/ci-github.md`).

À chaque push sur `main` ou `dev_emilien` :

1. récupérer le code ;
2. installer Python 3.12 et les dépendances ;
3. **lint** : ruff + flake8 ;
4. **tests** : pytest, avec une base PostgreSQL jetable fournie par GitHub ;
5. **build** de l'image Docker ;
6. **publication** sur `ghcr.io/adam-blf/projet-m2ops` (image publique).

Tags : `:<sha>`, `:<date>-<sha>`, `:dev_emilien` (et `:latest` sur `main`).
Une PR vers `main` fait les étapes 1 à 5, sans publication.

Si une étape échoue, la suite est annulée : **aucune image n'est publiée si un
test casse**.

---

## ③ Le déploiement : Terraform → k3s ✅

Fichiers : `terraform/*.tf`, lancés par `bin/tf` (qui lit les identifiants
dans `.env`). Fiche sur la syntaxe : `docs/terraform-syntaxe.md`.

`bin/tf apply` crée ou met à jour, dans le namespace `m2ops` :

| Objet | Rôle |
|---|---|
| Secret `m2ops-db` | identifiants PostgreSQL (venus de `.env`, jamais dans git) |
| StatefulSet `postgres` + Service `db` | la base, données dans `/srv/appdata/m2ops/postgres` |
| CronJob `collector` | la collecte, tous les jours à 7 h (heure de Paris) |
| CronJob `purge` | la purge, tous les jours à 7 h 30 |
| Job `grafana-role` | crée le rôle PostgreSQL `grafana_ro` (lecture seule) |
| Deployment `grafana` + ConfigMaps | Grafana 12.4.3, sa source de données et son tableau de bord |

L'état Terraform (`terraform.tfstate`, qui contient des mots de passe) reste
sur le serveur, en dehors de git.

⚠️ **Ce qui n'est pas encore automatique** : k3s utilise toujours l'image
`localhost/m2ops-collector:0.1`, importée à la main. Brancher k3s sur l'image
publiée par la CI est la partie CD (déploiement continu), encore à faire.

---

## ④ Chaque matin, sans personne ✅

### 7 h 00 : la collecte

Pour chacune des 5 sources (Le Monde, La Croix, Le Dauphiné Libéré,
France 3 Bretagne, Midi Libre) :

1. **robots.txt** vérifié (une fois par jour et par domaine) ;
2. **GET conditionnel** (ETag / Last-Modified) : si rien n'a changé, le
   serveur répond 304 et on ne retélécharge rien ;
3. **brut sauvegardé** avant toute analyse : `data/raw/<jour>/<source>/<heure>.xml.gz` ;
4. **parsing** : titre, extrait (200 caractères maximum), lien, date, rubrique ;
5. **insertion** dans `articles_bruts` (les URL déjà connues sont ignorées) ;
6. 🟡 **état de la source** écrit dans `sources` ;
7. une ligne dans `data/logs/fetch_log.jsonl` et sur la sortie du conteneur.

Le passage complet est tracé dans 🟡 `passages`. Une source en panne ne bloque
jamais les autres.

### 7 h 30 : la purge

Elle supprime tout ce qui a plus de 7 jours : les articles en base, les
dossiers bruts et les lignes de log. 🟡 Son passage est tracé dans `passages`.

### Bilan des 7 derniers jours (17 → 23/11)

Les 7 collectes ont toutes réussi (5/5 sources), avec 129 à 179 nouveaux
articles par jour. Les premières vraies purges ont eu lieu le 22/11 (276
articles) et le 23/11 (134). La base garde exactement 7 jours.

---

## ⑤ L'observation : Grafana ✅

- Adresse : `http://servemilien:30300` (compte `admin`, mot de passe via
  `bin/tf output -raw grafana_admin_password`).
- Grafana lit la base avec le rôle **`grafana_ro`** : lecture seule, toute
  écriture est refusée.
- Tableau de bord « M2Ops - Articles collectés » : compteurs, articles par jour
  et par source, fraîcheur par source, liste filtrable des derniers articles.

---

## Les données, en résumé

| Où | Quoi | Durée de vie |
|---|---|---|
| table `articles_bruts` | les articles | 7 jours |
| table `sources` 🟡 | l'état actuel de chaque source | permanente (1 ligne par source) |
| table `passages` 🟡 | l'historique des exécutions | permanente (2 lignes par jour) |
| `data/raw/` | les flux bruts compressés | 7 jours |
| `data/logs/*.jsonl` | les journaux détaillés | 7 jours |
| `data/state/` | ETag, Last-Modified, cache robots.txt | permanent |

---

## La suite

**Pour finir ce qui est en cours** :

1. 🟡 commit et push des tables `sources` / `passages` (la CI publie la nouvelle image) ;
2. ⏳ mettre cette image en production dans k3s ;
3. ⏳ ajouter deux panneaux Grafana : « état des sources » et « passages ».

**Les prochaines boîtes du pipeline (TD 4 à 9)** :

| TD | Ce qui s'ajoute |
|---|---|
| TD 4 | règles d'exclusion, table `articles_propres`, rapport de qualité |
| TD 5 | regroupement des articles en thèmes, chaque run tracé |
| TD 6 | évaluation automatique du modèle, registre de versions, retour arrière |
| TD 7 | l'édition de 7 h, publiée sans geste humain |
| TD 8 | alertes (vers ntfy), runbook, sauvegarde restaurée |
| TD 9 | reconstruction de zéro, chronométrée |
