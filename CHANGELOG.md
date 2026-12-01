# Changelog

Format inspire de Keep a Changelog, versions en semver (`pyproject.toml` fait foi).

## [1.4.0] - 2026-12-01 - Une gazette qui se lit comme un brief

### Ajoute
- Nouveau design de l'edition (direction « Brief » validee par Adam) : titres en Anybody,
  texte en Literata, une couleur par rubrique (contraste AA mesure en clair et en sombre),
  sommaire de rubriques en pastilles, sujet de tete en pleine largeur puis cartes en grille,
  chiffres mis en avant, articles repliables, « En bref » numerote. Style dans
  `src/gazette_css.py`.
- Les polices sont servies a cote des pages (`editions/fonts/`), copiees par `publish`, jamais
  depuis un CDN. CSP de nginx : `font-src 'self'` ajoute (`terraform/edition.tf`).

 - 2026-12-01 - Les autres pays a l'international

### Corrige
- Les legislatives espagnoles sortaient en Politique : 21 etiquettes RSS International contre
  11 Politique, mais aucune a 40 %, et l'etiquette « Espagne » ne menait nulle part. La regle
  International passe avant Politique et reconnait les pays les plus cites ; une avance d'une
  fois et demie sur la deuxieme etiquette (3 votes au moins) suffit desormais, avant le repli
  sur le centre de rubrique.

## [1.3.0] - 2026-12-01 - Une histoire par sujet, des rubriques, un resume

### Ajoute
- `src/sujets.py` : d'un groupe HDBSCAN a des histoires (decoupage par noms propres,
  fusion des jumelles, rattachement du bruit) et rubrique de chaque histoire (vote RSS, sinon
  centre de rubrique appris sur le jour). Migration 010 : `themes.rubrique`, `nb_sources`.
- `src/resume.py` : resume extractif de chaque sujet, deux extraits RSS attribues, et sa
  portee (medias, regionaux, nationaux). Sans LLM.
- Edition `schema_version` 1.1 : sujets par rubrique (14 au plus, 4 par rubrique), titre-
  manchette, section « En bref » pour les faits divers et proces locaux.

### Change
- HDBSCAN `min_cluster_size` 3 ; rang d'un sujet = nombre de medias, puis taille.
- `docs/donnees.md` : l'edition cite desormais de courts extraits (exception de revue de
  presse) ; `docs/mlops.md` : la refonte et ses mesures.
- Terraform : cache persistant du modele pour `matin`, limite memoire de `backup`.
- `docs/securite.md`, `docs/infra.md`, `docs/exploitation.md` : disque non chiffre (releve),
  consommation mesuree et optimisation proposee, revue de derive planifiee.

### Corrige
- Les fichiers de l'edition etaient ecrits en 600, illisibles par nginx : 644.
- Les PDF des rapports par TD n'etaient pas versionnes (`*.pdf` ignore).

## [1.2.2] - 2026-12-01 - Base de production issue de la V1

### Corrige
- Collecte et nettoyage en erreur en production (`url_flux`, puis `actif` absents) : la
  table `sources` venait de la V1 et la migration 002, en `CREATE TABLE IF NOT EXISTS`,
  l'avait sautee. Migration `009_sources_depuis_v1.sql` (ajout des colonnes, reprise des
  donnees V1, rien de supprime), test `tests/test_migration_v1.py` sur le schema exact de
  la production.

## [1.2.1] - 2026-12-01 - Grafana demarre sans webhook

### Corrige
- Grafana ne demarrait plus quand `ALERT_WEBHOOK_URL` etait vide : le contact point
  Discord provisionne n'avait pas d'URL. Le point de contact sort de `alerting.yaml` ;
  `terraform/grafana.tf` choisit `contact-discord.yaml` si l'URL est renseignee, sinon
  `contact-aucun.yaml`, qui purge l'ancien contact point de la base Grafana et remet les
  politiques par defaut. Incident consigne dans `docs/journal.md`.

### Change
- `docs/runbook.md` : le test des alertes selon qu'un point de contact existe ou non.
- `bot/README.md`, `bot/gazette_bot.py` : les alertes ne passent par Discord que si le
  webhook est renseigne.

## [1.2.0] - 2026-12-01 - Fusion des branches, rapports par TD

### Ajoute
- Table `passages` (migration 008) : une ligne par collecte ou purge, statut `ok`,
  `partiel` ou `echec` (`storage.start_passage`, `finish_passage`,
  `collect.statut_passage`). Venue de `dev_emilien`, tests dans `tests/test_passages.py`.
- Panneau « Passages de collecte et de purge (7 jours) » sur le tableau de bord.
- `docs/rapports/` : un rapport par TD, en PDF a la charte EFREI et en Markdown, generes
  depuis `docs/rapports/pdf/contenu.py` (`python docs/rapports/pdf/build.py`).
- `requirements-docs.txt` : dependances de generation des PDF (fpdf2, pillow, fonttools,
  pymupdf), jusque-la non declarees.

### Change
- Toutes les branches fusionnees dans `main` : `feat/discord-bot`, `td9/securite`,
  `td6/evaluation-registre`, `td2/socle-ci`, `dev_emilien`. Pour `dev_emilien`, l'ecriture
  de `sources` reste celle de `src/sources_state.py` (schema inline et `upsert_source`
  retires, doublon de la migration 002).
- `docs/ci-cd.md`, `docs/ci-github.md` : les dix etapes reelles de la CI (evaluation,
  gitleaks, trivy), duree mesuree sur `main`. `docs/pipeline.md` marque comme instantane
  du 23/11. `docs/tables-sources-passages.md` reecrit pour le schema fusionne.
- Rapport : 107 tests, quatre tags d'image ; PDF regenere.

### Corrige
- `scripts/rapport.py` ne generait plus le PDF avec fpdf2 2.8 (tables bitmap de Cambria) :
  elles sont retirees a l'extraction.
- Le registre refuse un jeu de parametres incomplet (branche `td6/evaluation-registre`).

## [1.1.0] - 2026-11-30 - Bot Discord

### Ajoute
- Bot Discord (`bot/gazette_bot.py`, discord.py) a mettre dans un serveur : commandes
  slash `/gazette` (poste l'edition du jour, un encart par theme, titres cliquables) et
  `/etat` (fraicheur de l'edition). Il lit l'edition deja publiee (`EDITION_JSON`), ne
  touche pas la base, n'a aucun intent privilegie. `bot/README.md` donne la creation de
  l'app, l'URL d'invitation et le lancement ; le jeton reste dans `.env` (jamais commite).
- `.env.example` complete : `DISCORD_BOT_TOKEN`, `EDITION_JSON`, `DISCORD_GUILD_ID`,
  `GAZETTE_CHANNEL_ID`.

Les alertes du TD 8 poussaient deja sur Discord via le contact point `type: discord` de
Grafana (`terraform/grafana/alerting.yaml`) ; le bot complete par des commandes.

## [1.0.0] - 2026-11-30 - TD 10, livraison

### Ajoute
- Rapport technique `docs/rapport.md` rendu en `docs/rapport.pdf` (`scripts/rapport.py`,
  FPDF2), avec la table des 17 criteres en annexe : pour chacun, la section du rapport et
  le fichier du depot qui y repond.
- README reecrit : lancement en deux commandes, schema d'architecture reel, planning des
  CronJobs, les dix TD, la CI/CD, la stack, les liens vers `docs/`, les badges d'etat.

### Modifie
- Integration des branches TD 2 a TD 10 sur `main` en une livraison unique et relue.

### Retire
- `CI-CD-SECURITE.md` (racine) : analyse obsolete d'une ancienne CI (sans gitleaks ni
  trivy, depuis implementes). La securite vit dans `docs/securite.md` et `docs/ci-cd.md`.

## [0.9.0] - 2026-11-28 - TD 9 (part non-infra)

### Ajoute
- `docs/securite.md` : inventaire des secrets (ou ils vivent, d'ou ils viennent, comment
  les faire tourner) et chiffrement verifie (212 sources sur 212 en HTTPS, edition en HTTP
  interne, base `sslmode: disable` sur reseau prive). L'infrastructure en code (Terraform,
  reconstruction chronometree, cout, optimisation) est portee par Emilien.

## [0.8.0] - 2026-11-28 - TD 8

### Ajoute
- Supervision Grafana : tableau de bord « La gazette, supervision » genere par
  `scripts/gen_dashboard.py` (edition du jour, etapes, sources, machine, modele, securite),
  provisionne et verrouille (`allowUiUpdates: false`).
- Alertes provisionnees (`terraform/grafana/alerting.yaml`) : edition non publiee a 7 h 30,
  collecte en panne depuis 2 h, modele recale deux jours de suite ; chacune avec son
  `runbook_url`. Point de contact webhook (secret `m2ops-alert`).
- Prometheus et node-exporter (`terraform/monitoring.tf`) : metriques machine (CPU, memoire,
  disque) et fichiers `.prom` des etapes via le collecteur textfile, gardees 15 jours.
- Table `collectes` (migration 007), une ligne par source et par passage.
- Sauvegarde de la base : CronJob `backup` a 7 h 20 (`pg_dump --clean`, 14 gardees),
  restauration decrite dans `docs/runbook.md`.
- CI : scan de secrets (gitleaks) et scan de l'image (trivy, CVE critiques et hautes).
- `docs/runbook.md`, `docs/deploiement.md`.

### Corrige
- Le dossier `data/metrics` est declare `Directory` (proprietaire 1000) : cree par k3s il
  serait a root et les jobs ne pourraient plus y ecrire.

## [0.7.0] - 2026-11-28 - TD 7

### Ajoute
- Edition du matin en HTML et JSON, controles bloquants en sortie, archive et URL stable.
- Enchainement `python -m src.matin` (CronJob `matin` a 6 h 50, remplace `themes`), metriques
  de duree et de volume, table `editions` (migration 006).
- Deployment `edition` (nginx non root, lecture seule, NodePort 30080), service compose.
- `docs/exploitation.md`, `docs/journal.md`, `docs/ci-cd.md`, `docs/infra.md`, contrat de sortie.

### Corrige
- Le registre refuse un jeu de parametres incomplet ; l'edition ne lit que les runs de la
  version en production.

## [0.6.0] - 2026-11-28 - TD 6

### Ajoute
- Evaluation automatique a seuils et regle de derive (`config/evaluation.yaml`), verdict par run.
- Registre `versions_modele` et journal `registre_evenements` (migration 005), relectures.
- Promotion automatique des candidats, recalage, retour arriere par commande.
- Evaluation dans la CI sur l'instantane des vecteurs d'hier (`src/eval_ci.py`).
- `GIT_SHA` dans l'image, `docs/fiche-modele.md`.

### Corrige
- Les noms de themes gardent leurs accents.

## [0.5.0] - 2026-11-28 - TD 5

### Ajoute
- Vectorisation multilingue sur CPU (fastembed) avec cache en base (`embeddings`).
- Regroupement HDBSCAN et nommage c-TF-IDF, parametres dans `config/clustering.yaml`.
- Tables `runs`, `themes`, `articles_themes` (migration 004) ; chaque run trace.
- CronJob `themes` a 6 h 50, service compose `themes`, `docs/mlops.md`.

### Modifie
- Choix revise sur mesures : encodeur et HDBSCAN plutot que TF-IDF et KMeans, table `runs`
  plutot que MLflow (cadrage annote).

## [0.4.0] - 2026-11-28 - TD 4

### Ajoute
- Normalisation des articles (`src/normalize.py`), une fonction pure et un test par transformation.
- 14 regles d'exclusion identifiees (`src/rules.py`), dedoublonnage exact et approche (Jaccard).
- Tables `articles_propres` et `rejets` (migration 003), tracabilite propre -> brut -> source.
- Nettoyage `python -m src.clean`, rapport de qualite du jour en Markdown et JSON.
- Controles de qualite sur les donnees reelles, metriques Prometheus, alerte webhook.
- CronJob `clean` (15 min apres chaque collecte), Secret `m2ops-alert`, service compose `clean`.
- Purge des rapports de plus de 90 jours.

### Modifie
- R06 limitee aux bulletins meteo dates, rubrique Jeux retiree de R10, controle de taux de
  rejet limite aux regles de contenu (voir docs/qualite.md).

## [0.3.0] - 2026-11-28 - TD 3 complete

### Ajoute
- Schema versionne : `migrations/NNN_*.sql`, `src/migrate.py`, table `schema_migrations`.
- Table `sources` : derniere reussite, echecs consecutifs, ETag, mise en sommeil au 3e echec,
  reveil manuel (`python -m src.sources_state --reveiller NOM`).
- Sources de secours : URL de secours par titre, editions departementales activees si une
  principale dort.
- `sources.csv` refait : 190 sources, 101 departements, tout l'eventail politique, colonnes
  `departements`, `media`, `orientation`, `role`, `acces_secours`.
- `scripts/verifier_sources.py` : verification HTTP, robots.txt et items de chaque flux.
- Tests : source en panne (serveur local 503), zero doublon et migrations contre PostgreSQL.
- `docs/donnees.md` (contrat et dictionnaire), `docs/qualite.md` (dix pollueurs reels).

### Modifie
- Collecte toutes les 30 min, toutes les sources (Terraform `collect_schedule`, `sources`).
- CI : service PostgreSQL pour les tests base.

### Corrige
- `robots.txt` demande dans le schema du flux (et non toujours en https).
- Cache `robots.txt` : `hote:port` remplace par un nom de fichier valide sous Windows.

## [0.2.0] - 2026-11-20 - TD 3 V1 (Emilien)
- Collecte quotidienne, purge J+7, deploiement k3s par Terraform, Grafana, CI ghcr.io.

## [0.1.0] - 2026-11-13 - TD 1 et TD 2
- Cadrage, architecture, sources, socle conteneurs et CI.
