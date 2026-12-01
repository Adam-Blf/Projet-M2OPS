# La gazette

## Rapport technique du projet M2Ops

Mastère Data Engineering et IA de l'EFREI, bloc 3 (RNCP40875, Expert en ingenierie des
donnees), partie 2 de l'evaluation. Competences C7.1 a C8.2.

Equipe : Adam Beloucif et Emilien Morice. Promotion 2025-2027. Depot :
github.com/Adam-Blf/Projet-M2OPS.

Ce rapport decrit une revue de presse automatisee qui, chaque matin a 7 h, publie une page
de synthese de l'actualite francaise regroupee par theme. Il est ecrit pour un lecteur
technique qui n'a jamais vu le projet. La question evaluee n'est pas "ca marche sur un
poste" mais "a-t-il tourne tous les matins sans personne, et comment le savons-nous".
Chaque affirmation renvoie donc a sa preuve : un fichier du depot, un run de la chaine
d'integration, un chiffre mesure. La table des 17 criteres, en annexe A, dit pour chacun ou
le lire ; c'est la premiere page a ouvrir a cote du depot.

---

## 1. Contexte et perimetre

**Ce que fait la gazette.** Elle collecte les flux RSS de la presse francaise, en retire les
doublons et le bruit, regroupe les articles d'une meme journee par theme, puis publie une
edition HTML a 7 h. Un lecteur ouvre une page unique et voit, par theme, trois a cinq titres
de sources differentes, avec le lien vers l'article d'origine. Rien n'est reecrit : la
gazette cite et oriente, elle ne reproduit pas le texte des articles. Ce n'est pas un lecteur
d'actualite de plus, c'est un radar editorial qui repond a une seule question : de quoi parle
la presse ce matin.

**Ce qu'elle ne fait pas.** Pas de texte integral (droit d'auteur, conditions des sources) :
seuls le titre, un extrait court (200 caracteres au plus), le lien et la date sont gardes.
Pas de resume genere, pas de commentaire editorial, pas de collecte de donnees personnelles.
Pas de temps reel a la seconde : la fraicheur visee est la journee, ce qui borne le cout et
la charge sur les sources.

**Les sources et leurs conditions.** 190 sources de presse francaise (168 principales,
22 de secours), couvrant les 101 departements, toute la presse quotidienne nationale et
regionale et tout l'echiquier politique. Ce dernier point est une decision assumee (28/11) :
la version initiale ecartait l'extreme droite ; elle a ete corrigee pour qu'aucune
sensibilite ne soit sur-representee ni censuree, car un radar editorial honnete ne choisit
pas ce dont la presse a le droit de parler. Chaque source est lue par son flux RSS public,
avec un `User-Agent` qui identifie le projet, en respectant son `robots.txt` et ses en-tetes
conditionnels (`If-None-Match`, `If-Modified-Since`) pour ne pas la solliciter inutilement.
Un premier essai reel a lu 168 sources en 65 s, 0 erreur, 3 520 articles. La liste et les
conditions sont dans `sources.csv` et `docs/donnees.md`.

Couvre : chapitre 1 du syllabus, critere C7.1.

---

## 2. Architecture et choix

**Le schema d'ensemble.** Six etapes, chacune un module Python testable, enchainees par
l'ordonnanceur de la machine de production :

1. **Collecte** (`src/collect.py`) : lit les flux, sauvegarde la reponse brute compressee,
   en extrait les articles (`src/reader.py`), les range dans `articles_bruts`. Toutes les
   30 minutes.
2. **Nettoyage** (`src/clean.py`, `src/rules.py`, `src/normalize.py`) : normalise, applique
   les 14 regles d'exclusion et le dedoublonnage, ecrit `articles_propres` et `rejets`,
   distincts du brut. 15 et 45 de chaque heure.
3. **Regroupement** (`src/themes.py`, `src/embeddings.py`) : plonge les titres en vecteurs,
   les regroupe par proximite, nomme chaque theme.
4. **Evaluation et registre** (`src/evaluation.py`, `src/registry.py`) : note chaque run,
   decide de promouvoir ou de recaler le modele, garde l'historique dans la base.
5. **Edition** (`src/edition.py`, `src/publish.py`) : choisit les titres, rend la page HTML
   et le JSON dates, controle la sortie avant publication (`src/controls.py`).
6. **Supervision** (Grafana, Prometheus, node-exporter) : tableau de bord et alertes.

Les etapes 3 a 5 sont enchainees a 6 h 50 par `src/matin.py`, pour que l'edition de 7 h
n'ait plus qu'a regrouper et publier des articles deja collectes et nettoyes dans la nuit.
Le planning des taches (heure de Paris) est fixe et decrit en code :

| Tache | Quand | Module |
|---|---|---|
| collector | toutes les 30 min | `src/collect.py` |
| clean (nettoyage, rapport, controles) | 15 et 45 de chaque heure | `src/clean.py` |
| matin (themes + edition) | 6 h 50 | `src/matin.py` |
| purge (brut de plus de 7 j) | 7 h 30 | `src/purge.py` |
| backup (`pg_dump`) | 7 h 20 | `scripts/sauvegarde.sh` |

**Ce qui circule entre les etapes.** Chaque fleche du pipeline porte une charge et un volume
attendus, ce qui dimensionne la base et les limites memoire :

| De | Vers | Charge | Volume par jour |
|---|---|---|---|
| Collecte | `articles_bruts` | titre, extrait, lien, date, source, rubrique | quelques milliers |
| Nettoyage | `articles_propres`, `rejets` | articles retenus et rejets traces par regle | environ deux tiers gardes |
| Regroupement | `runs` | vecteurs, parametres, metriques de cohesion | un run par edition |
| Registre | Edition | version du modele qui a produit l'edition | une version par jour |
| Toutes | Supervision | compteurs, durees, erreurs par source | un enregistrement par etape |

**Les outils retenus et les alternatives ecartees.**

| Couche | Retenu | Ecarte, et pourquoi |
|---|---|---|
| Langage | Python 3.12 | - |
| Base | PostgreSQL 16 | SQLite : pas de concurrence ni de role de lecture ; un document store : les donnees sont relationnelles |
| Vecteurs | fastembed (ONNX), MiniLM multilingue | une API distante : cout, dependance reseau, donnees qui sortent ; un gros modele : trop lourd pour la machine |
| Regroupement | HDBSCAN | KMeans : impose un nombre de themes fixe, melange les sujets (silhouette 0,07 contre 0,34 pour HDBSCAN, mesure au TD 5) |
| Registre modele | tables `runs` et `versions_modele` | MLflow : un service de plus a heberger et superviser pour un besoin que deux tables couvrent |
| Ordonnancement | CronJobs k3s | cron systeme : pas decrit en code, pas supervise |
| Infra | Terraform sur k3s | clics dans une console : pas reproductible, pas versionne |
| Hebergement | machine d'Emilien (k3s), accord du jury | Azure (credit Students) : garde en reserve, compare dans `docs/infra.md` |

Chaque choix est reversible et documente. Le passage de KMeans a HDBSCAN et de MLflow aux
tables `runs` est une revision du cadrage du TD 1, justifiee par la mesure et consignee dans
`docs/architecture.md` et `docs/mlops.md`. La veille qui a guide ces choix est dans la note
de veille du TD 1.

Couvre : chapitres 1 et 6, critere C7.1.

---

## 3. Integration et livraison continues

**Du commit a l'edition.** La chaine d'integration (`.github/workflows/ci.yml`) se declenche
a chaque push sur `main` et a chaque pull request vers `main`. Dans l'ordre :

1. lint : `ruff check .` puis `flake8 src/ tests/ --max-line-length=100` ;
2. tests : `pytest` contre un vrai PostgreSQL 16 de service (migrations, zero doublon, etat
   des sources) ;
3. evaluation du modele (`src/eval_ci.py`) sur un instantane de vecteurs d'hier, sans texte :
   une pull request qui degrade les themes au-dela des seuils passe au rouge ;
4. scan de secrets sur tout l'historique (`gitleaks`) ;
5. construction de l'image Docker ;
6. scan de l'image (`trivy`, CVE critiques et hautes, corrigeables) ;
7. publication sur `ghcr.io`, jamais depuis une pull request.

Les images portent quatre tags : le sha court, `YYYYMMDDHHMMSS-sha`, le nom de branche, et
`latest` sur `main`, pour qu'on sache toujours d'ou vient une image qui tourne.

**Ce qui bloque.** La branche `main` est protegee : le check `build-and-test` est exige et
le `push --force` est interdit. Une CI rouge (un test qui casse, une regle de lint, un
secret detecte, une CVE critique corrigeable, une degradation des themes) empeche la fusion,
donc le deploiement. Aucune etape n'est manuelle entre le commit et l'edition.

**Le durcissement prouve a la livraison.** La fusion finale (integration des TD 2 a 10 en une
pull request relue) a servi de preuve a l'exigence "une CI rouge bloque". Trois echecs reels
ont ete corriges avant de pouvoir fusionner, chacun consigne :

- l'action `trivy` epinglee ne se resolvait plus (ses versions cassent leurs dependances
  transitives) : remplacee par un binaire `trivy` epingle (v0.76.2) appele directement ;
- `gitleaks` echouait sur un clone superficiel : `fetch-depth: 0` pour lui donner tout
  l'historique ;
- `trivy` a trouve une vraie vulnerabilite corrigeable (CVE-2026-124851, HIGH, `libzstd1`
  de l'image de base) : corrigee par les mises a jour de securite du systeme dans l'etage
  final du `Dockerfile`.

Ce sont exactement les cas que la chaine doit attraper ; les voir echouer puis passer au vert
est la preuve que la porte fonctionne.

**Le delai mesure.** Le temps entre un commit et une edition qui l'utilise se decompose : CI
(build et tests) de quelques minutes, puis la prochaine edition programmee a 7 h. Le detail
et la mesure sont dans `docs/ci-cd.md`.

Couvre : chapitre 2, critere C7.2.

---

## 4. Les donnees, en continu

**La collecte au fil de la journee.** Toutes les 30 minutes, les 168 sources principales
sont lues (environ 60 a 95 s, sans erreur reseau en marche normale). Une source qui echoue
trois fois de suite est endormie et sa source de secours prend le relais
(`src/sources_state.py`, colonne `acces_secours` de `sources.csv`), ce qui a ete prouve par
un test de mise en sommeil a 3 echecs et un test de reponse 503. La reponse brute est
sauvegardee compressee avant tout parsing, pour pouvoir rejouer une journee sans re-solliciter
les sources. Le pipeline est idempotent : deux passages sur le meme flux ne creent pas de
doublon (cle d'unicite par URL canonique), prouve par un test "zero doublon" execute contre
le vrai PostgreSQL de la CI (`tests/test_db.py`).

**Le nettoyage et la qualite.** Quatorze regles d'exclusion documentees (`src/rules.py`,
R01 a R14) retirent les articles sans titre ou sans lien, trop vieux, hors langue, et les
doublons exacts puis approches (Jaccard des titres superieur ou egal a 0,8). Chaque regle est
justifiee par ses faux positifs reels dans `docs/qualite.md` : une regle de filtrage ne se
prouve pas sur ce qu'elle retire mais sur ce qu'elle a failli retirer a tort. Un rapport de
qualite quotidien (`src/report.py`) et six controles bloquants (`src/controls.py`) mesurent
le taux de rejet par source, la fraicheur, la part de dates estimees. Premier passage reel :
5 939 entrants, 3 372 gardes, soit une bonne part ecartee, coherent avec le volume de
doublons d'une matinee de presse.

**La conformite.** Pas de donnees personnelles : la gazette ne traite que des titres et des
liens publics. Les conditions des sources sont respectees (`robots.txt`, extrait limite a
200 caracteres, texte integral jamais stocke). La retention est ecrite et appliquee : le brut
expire a 7 jours (CronJob `purge`), les editions sont archivees en fichiers statiques dates.

**Le contrat de donnees et la tracabilite.** Un contrat (schema, fraicheur, retention) et un
dictionnaire des champs sont dans `docs/donnees.md`. Le schema est en migrations versionnees
(`migrations/NNN_*.sql`, table `schema_migrations`), jamais modifie a la main. La tracabilite
est complete : d'un titre de l'edition, on remonte par `run_id`, `source_id` et la regle
appliquee jusqu'au flux d'origine et a sa reponse brute conservee.

Couvre : chapitre 3, critere C7.3.

---

## 5. Le modele

**Le regroupement.** Les titres d'une journee sont plonges en vecteurs par un modele
d'embeddings multilingue (fastembed, MiniLM, ONNX sur CPU), avec un cache en base : 2 min 16
au premier run, 11 s ensuite grace au cache. Ils sont regroupes par HDBSCAN
(`min_cluster_size=5`, `min_samples=2`), qui a l'avantage sur KMeans de ne pas imposer un
nombre de themes et de laisser du bruit non classe plutot que de forcer un rattachement.
Chaque theme est nomme par les termes les plus distinctifs de ses titres (c-TF-IDF, accents
gardes). Un premier run reel a donne 83 themes sur 2 221 articles ; un run d'edition type en
donne une trentaine, avec une silhouette d'environ 0,34 contre 0,07 pour KMeans.

**L'evaluation et les versions.** Chaque run est evalue (silhouette, part de bruit, nombre de
themes, un echantillon relu a la main) contre les seuils de `config/evaluation.yaml`, avec un
verdict `ok`, `revue` ou `recale`. Tout est trace dans la base (`runs`, `versions_modele`,
migration 005) : donnees, parametres, metriques, artefacts. L'evaluation tourne aussi en CI
sur un instantane des vecteurs d'hier, sans republier le texte des articles.

**La promotion et le retour arriere.** Un run candidat est promu seulement s'il passe les
seuils ; sinon il est recale et la version en production reste en service. Le retour arriere
est teste (`python -m src.registry retour-arriere`), avec un aller-retour prouve v7 vers v6
vers v7 sur de vrais articles. La production est toujours lue depuis le registre au demarrage,
jamais le dernier run quel qu'il soit : ce choix a corrige un incident reel ou des runs de
test etaient passes en edition.

**La surveillance dans le temps.** Les metriques du modele sont suivies sur 30 jours dans le
tableau de bord. Une regle de derive (`modele recale ou en derive deux jours de suite`)
declenche la revue ou le re-entrainement. La relecture humaine d'un echantillon reste
necessaire et ne peut pas etre faite par l'outil. La fiche modele est dans
`docs/fiche-modele.md`.

Couvre : chapitre 4, critere C7.4.

---

## 6. Exploitation et supervision

**Le tableau de bord.** `scripts/gen_dashboard.py` genere le tableau de bord Grafana
(`terraform/grafana/la-gazette.json`), provisionne et verrouille (`allowUiUpdates: false`) :
il se modifie dans git, pas dans l'interface, pour qu'il ne derive pas en silence. Il montre
des metriques metier (edition du jour, fraicheur, volumes, rejets par regle, heure de
parution, SLO) et techniques (CPU, memoire, disque par node-exporter, taille de la base). Les
metriques des etapes sont exposees en fichiers `.prom` via le collecteur textfile de
Prometheus, gardees 15 jours. Le chargement du tableau et ses panneaux sont verifies par
capture.

**Les alertes.** Trois alertes provisionnees (`terraform/grafana/alerting.yaml`), chacune avec
un lien vers sa fiche du runbook : edition non publiee a 7 h 30, aucune collecte reussie
depuis 2 h, modele recale deux jours de suite. Elles ont ete prouvees de bout en bout :
Grafana branche sur une base vide, les deux premieres passent en alerte (`firing`) et le
message arrive sur un webhook local ; la base rebranchee, les deux levees (`resolved`)
arrivent environ 1 min 45 plus tard. Une alerte qui n'a jamais sonne n'est pas une alerte.

**Les incidents et la sauvegarde.** Le journal de bord (`docs/journal.md`) garde chaque
incident et son correctif : titres de test passes en edition, parametres factices promus par
un test, dossier `data/metrics` cree en root par k3s qui bloquait les jobs. Une sauvegarde
nocturne (`pg_dump --clean`, CronJob `backup`, 14 gardees) est restaurable, et la restauration
a ete prouvee : 336 lignes, table supprimee, restauration, le compte revient a 336. La
procedure est dans `docs/runbook.md`.

Les incidents des intersessions, consignes et corriges, montrent ce que la supervision a
attrape :

| Incident | Symptome | Correctif |
|---|---|---|
| Runs de test en edition | une edition citait des titres de test | lire la production depuis le registre, jamais le dernier run |
| Parametres factices promus | un run de test passait les seuils et etait promu | l'evaluation ignore les runs marques de test |
| `data/metrics` en root | k3s creait le dossier en root, les jobs ne pouvaient plus ecrire | dossier declare `Directory`, proprietaire 1000 |
| Migrations absentes de l'image | le `Dockerfile` ne copiait pas `migrations/` | ajout prouve par un build Docker reel |

**Les ressources et leur acces.** Les limites memoire de chaque etape sont declarees dans k3s
et argumentees par la mesure (`docs/infra.md`). L'acces est restreint : secrets hors du depot,
base non exposee hors du cluster, role PostgreSQL de lecture seule pour Grafana, tableau de
bord non ouvert anonymement, edition publique en lecture seule (nginx non root, NodePort).

Couvre : chapitre 5, critere C8.1.

---

## 7. L'infrastructure en code

**Ce qui est decrit.** Depuis le TD 3, tout ce qui fait tourner la gazette est en Terraform
(`terraform/`) : base, ordonnancement, edition, supervision, alertes, roles, volumes. Rien
n'est clique. Les tableaux de bord sont exportes en JSON et provisionnes ; les alertes sont
des regles en YAML ; les images sont epinglees a une version exacte. L'environnement de
developpement lui-meme est de l'infrastructure en code (`docker compose`), si bien qu'une
nouvelle personne lance le projet en deux commandes (`bin/dev`, `bin/test`).

**La reconstruction de zero et son temps.** Une commande (`bin/tf apply`) reconstruit
l'ensemble sur la machine de production, par-dessus les dossiers de donnees crees une fois. La
procedure, ecrite pour quelqu'un qui ne sait rien, est dans `docs/deploiement.md`. La
reconstruction chronometree, faite par une autre equipe, est le livrable du TD 9 (voir
limites).

**Les secrets.** Jamais commites, jamais dans une image : injectes par l'environnement via un
fichier `.env` ignore par git (`.env.example` documente chaque variable), convertis en
variables Terraform `TF_VAR_*` par `bin/tf`, et stockes dans des Secrets Kubernetes
(`m2ops-db`, `m2ops-alert`, `m2ops-grafana`). Le mot de passe n'apparait jamais dans la
description d'un pod (il est reference, pas inscrit). L'etat Terraform, qui contient les mots
de passe en clair, est en `600` et ignore par git. La procedure de rotation et l'inventaire
sont dans `docs/securite.md`. La chaine le verifie : `gitleaks` scanne tout l'historique a
chaque CI.

**La derive et le cout.** La verification que ce qui tourne est ce qui est decrit se fait par
`terraform plan` (un ecart signale une modification a la main). L'hebergement sur la machine
d'Emilien (i5-6400, 7,7 Gio, Debian 13, k3s), avec l'accord du jury, coute 0 euro ; le credit
Azure reste en reserve, chiffre et compare dans `docs/infra.md`. Un principe a guide les
arbitrages : un acces admin au cluster ne transforme pas un `kubectl apply` a la main en bonne
pratique ; tout deploiement passe par l'outil qui tient l'etat, sinon la derive est garantie.

Couvre : chapitre 6, critere C8.2.

---

## 8. Resultats mesures

| Objectif | Cible | Mesure | Tenu |
|---|---|---|---|
| Edition publiee le matin | avant 7 h 30, 95 % des jours | SLO suivi sur le tableau de bord | suivi en continu |
| Fraicheur des articles | moins de 24 h | panneau SLO, objectif 0 article plus vieux | suivi en continu |
| Couverture territoriale | 101 departements | 101 sur 101 dans `sources.csv` | oui |
| Qualite du regroupement | silhouette correcte | environ 0,34 (HDBSCAN contre 0,07 KMeans) | oui |
| Taux de retenue au nettoyage | majorite de bruit ecarte | 3 372 gardes sur 5 939 au premier passage | oui |
| Secrets dans le depot | zero | `gitleaks` bloquant sur tout l'historique | oui |
| CVE critiques ou hautes corrigeables | zero | `trivy` bloquant ; CVE-2026-124851 corrigee | oui |
| Cout d'hebergement | minimal | 0 euro (machine d'Emilien, accord du jury) | oui |
| Reproductibilite | tout en code | 100 % Terraform depuis le TD 3 ; 9 versions taguees | oui |

La chaine d'integration compte 107 tests automatises, dont les tests base contre un vrai
PostgreSQL (service de la CI) : migrations appliquees, regle de zero doublon, mise en sommeil
des sources, parseur sur fixture enregistree, controles qualite, retour arriere du registre.
L'image tourne avec un utilisateur non root et des mises a jour de securite du systeme
appliquees. Le depot porte des versions semver de `v0.1.0` a `v1.0.0` (9 releases GitHub), ce
qui rend chaque etat du projet reconstructible et date ; l'integration des TD 2 a 10 sur
`main` s'est faite en une pull request relue, CI verte, avec le co-auteur du binome sur les
commits.

Couvre : chapitres 5 a 7, criteres C8.1 et C8.2.

---

## 9. Limites, risques, recommandations

**Ce qui dependrait d'une seule machine.** La production tourne sur la machine personnelle
d'Emilien : la gazette depend de sa disponibilite et de son reseau, et l'URL n'est publique
que si la machine l'est. Recommandation : pour une mise en service durable, basculer sur Azure
(decrit en reserve dans `docs/infra.md`), ce qui donne une URL independante et une sauvegarde
de base geree ; le credit Students le permet pour la duree du jury.

**Le chiffrement en transit cote edition.** Les flux des sources sont tous en HTTPS (212 URL
sur 212, verifie). L'edition, servie en HTTP sur un NodePort interne (30080), passe en HTTPS depuis le 01/12 :
`tailscale serve` termine le TLS avec un certificat reconnu par les navigateurs, sur
`https://servemilien.tail1431b2.ts.net:8443/`, et la page reste reservee au reseau Tailscale.
La base n'est jointe qu'a l'interieur du cluster (`sslmode: disable` sur le reseau prive k3s).
A verifier et ecrire au TD 9 : chiffrement au repos de la base et des sauvegardes selon le
disque de l'hote (LUKS ou non).

**La reconstruction chronometree et la derive.** La reconstruction de zero mesuree, faite par
une autre equipe, la revue planifiee de la derive, le cout et l'optimisation chiffree sont le
coeur du TD 9, porte par Emilien ; a la date de ce rapport elles sont en cours. Le reste du
projet ne les attend pas : tout est deja decrit en code et fusionne sur `main`.

**La relecture du modele.** L'evaluation automatique est doublee d'une relecture humaine d'un
echantillon (`python -m src.registry relecture`) : elle doit etre faite regulierement, pas
seulement a la mise en place, sous peine de laisser une derive lente passer les seuils.

**L'equipe.** A deux, la charge de supervision repose sur peu de personnes ; la plateforme du
cours attend au moins trois membres. Le runbook et le journal de bord servent justement a ce
qu'un seul membre puisse retablir le service.

**Ce que nous ferions avec plus de temps.** Une alerte reelle sur un webhook d'equipe
(Discord ou Slack) sonnee une fois en production ; la bascule Azure chronometree pour mesurer
la reconstruction ; un rapport de qualite expose sur le tableau de bord plutot qu'en fichier.

Couvre : chapitre 7.

---

## Annexe A. Table des 17 criteres

Pour chaque critere de la grille Efrei (partie 2), la section du rapport et le fichier du
depot qui y repondent. C'est la premiere page a lire avec le depot ouvert.

| # | Competence | Critere | Section | Preuve au depot |
|---|---|---|---|---|
| 1 | C7.1 | Veille pour identifier les solutions efficaces | 2 | note de veille TD 1, `docs/architecture.md` |
| 2 | C7.1 | Containerisation et ordonnancement mobilises | 2, 7 | `Dockerfile`, `terraform/cronjobs.tf` |
| 3 | C7.2 | Livraison rapide et fiable (delai mesure) | 3 | `.github/workflows/ci.yml`, `docs/ci-cd.md` |
| 4 | C7.2 | Tests automatises integres | 3 | `tests/` (107 tests), etape Tests de la CI |
| 5 | C7.2 | Erreurs humaines reduites par l'automatisation | 3, 7 | CI, `.env` hors depot, `terraform/` |
| 6 | C7.3 | Automatisation, gestion efficace des donnees | 4 | `src/collect.py`, `src/clean.py`, `migrations/` |
| 7 | C7.3 | Qualite, securite, conformite garanties | 4 | `src/rules.py`, `src/controls.py`, `docs/qualite.md` |
| 8 | C7.3 | Alignes avec la gouvernance | 4 | `docs/donnees.md` (contrat, dictionnaire, tracabilite) |
| 9 | C7.4 | Modeles supervises, evalues, deployes | 5 | `src/evaluation.py`, `src/matin.py`, `src/eval_ci.py` |
| 10 | C7.4 | Versions gerees avec des outils appropries | 5 | `src/registry.py`, tables `runs`, `versions_modele` |
| 11 | C7.4 | Cycle de vie optimise | 5 | promotion par seuils, retour arriere, `docs/fiche-modele.md` |
| 12 | C8.1 | Monitoring des performances | 6 | `scripts/gen_dashboard.py`, `terraform/grafana/alerting.yaml` |
| 13 | C8.1 | Infrastructures ajustees (acces, limites) | 6 | limites k3s, roles, `docs/infra.md` |
| 14 | C8.1 | Resilience et conformite | 6 | `docs/runbook.md`, sauvegarde restauree, `docs/journal.md` |
| 15 | C8.2 | IaC versionne, pas clique | 7 | `terraform/` |
| 16 | C8.2 | Une commande reconstruit, secrets injectes, optimisation | 7, 9 | `docs/deploiement.md`, `.env.example`, `docs/infra.md` |
| 17 | C8.2 | Reconstruction chronometree, objectifs tenus | 7, 8 | `docs/deploiement.md`, `docs/infra.md` |

## Annexe B. Ou la gazette prepare la partie 1 (DP-700, C6.1 a C6.4)

| Competence | Ou le projet l'a fait pratiquer |
|---|---|
| C6.1 Stockage adapte et durable | brut en JSON, propre en tables, editions en fichiers statiques ; retention et dimensionnement (TD 3, 4, 7, 8) |
| C6.2 Pipelines cloud de bout en bout | collecte vers brut vers propre vers themes vers edition, orchestre et relancable (TD 3 a 7) |
| C6.3 Securite (chiffrement, acces, conformite) | TLS vers les sources, secrets injectes, roles de base, tableau de bord protege (TD 8, 9) |
| C6.4 Optimisation par KPI | SLO, cout, securite suivis et relies a des indicateurs (TD 8, 9) |
