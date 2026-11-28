# La gazette

## Rapport technique du projet M2Ops

Mastère Data Engineering et IA de l'EFREI, bloc 3 (RNCP40875, Expert en ingenierie des
donnees), partie 2 de l'evaluation. Competences C7.1 a C8.2.

Equipe : Adam Beloucif et Emilien Morice. Promotion 2025-2027. Depot :
github.com/Adam-Blf/Projet-M2OPS.

Ce rapport decrit une revue de presse automatisee qui, chaque matin a 7 h, publie une page
de synthese de l'actualite francaise regroupee par theme. Il est ecrit pour un lecteur
technique qui n'a jamais vu le projet. Chaque affirmation renvoie a sa preuve : un fichier du
depot, un run de la chaine d'integration, un chiffre mesure. La table des 17 criteres, en
annexe A, dit pour chacun ou le lire.

---

## 1. Contexte et perimetre

**Ce que fait la gazette.** Elle collecte les flux RSS de la presse francaise, en retire les
doublons et le bruit, regroupe les articles d'une meme journee par theme, puis publie une
edition HTML a 7 h. Un lecteur ouvre une page unique et voit, par theme, trois a cinq titres
de sources differentes, avec le lien vers l'article d'origine. Rien n'est reecrit : la
gazette cite et oriente, elle ne reproduit pas le texte des articles.

**Ce qu'elle ne fait pas.** Pas de texte integral (droit d'auteur, conditions des sources) :
seuls le titre, un extrait court, le lien et la date sont gardes. Pas de resume genere, pas
de commentaire editorial, pas de collecte de donnees personnelles. Pas de temps reel a la
seconde : la fraicheur visee est la journee.

**Les sources et leurs conditions.** 190 sources de presse francaise (168 principales,
22 de secours), couvrant les 101 departements, toute la presse quotidienne nationale et
regionale et tout l'echiquier politique, afin qu'aucune sensibilite ne soit sur-representee.
Chaque source est lue par son flux RSS public, avec un `User-Agent` qui identifie le projet,
en respectant son `robots.txt` et ses en-tetes conditionnels (`If-None-Match`,
`If-Modified-Since`) pour ne pas la solliciter inutilement. La liste et les conditions sont
dans `sources.csv` et `docs/donnees.md`.

Couvre : chapitre 1 du syllabus, critere C7.1.

---

## 2. Architecture et choix

**Le schema d'ensemble.** Six etapes, chacune un module Python testable, enchainees par
l'ordonnanceur de la machine de production :

1. **Collecte** (`src/collect.py`) : lit les flux, sauvegarde la reponse brute, en extrait
   les articles, les range dans la base. Toutes les 30 minutes.
2. **Nettoyage** (`src/clean.py`, `src/rules.py`) : applique les regles d'exclusion et le
   dedoublonnage, ecrit un stockage propre distinct du brut. 15 minutes apres chaque collecte.
3. **Regroupement** (`src/themes.py`) : plonge les titres en vecteurs, les regroupe par
   proximite, nomme chaque theme.
4. **Evaluation et registre** (`src/evaluation.py`, `src/registry.py`) : note chaque run,
   decide de promouvoir ou de recaler le modele, garde l'historique.
5. **Edition** (`src/edition.py`, `src/publish.py`) : choisit les titres, rend la page HTML
   et le JSON, controle la sortie avant publication.
6. **Supervision** (Grafana, Prometheus) : tableau de bord et alertes.

Les etapes 3 a 5 sont enchainees a 6 h 50 par `src/matin.py`, pour que l'edition de 7 h
n'ait plus qu'a regrouper et publier des articles deja collectes et nettoyes dans la nuit.

**Les outils retenus et les alternatives ecartees.**

| Couche | Retenu | Ecarte, et pourquoi |
|---|---|---|
| Langage | Python 3.12 | - |
| Base | PostgreSQL 16 | SQLite : pas de concurrence ni de role de lecture ; un document store : les donnees sont relationnelles |
| Vecteurs | fastembed (ONNX), modele multilingue MiniLM | une API distante : coute, dependance reseau, donnees qui sortent ; un gros modele : trop lourd pour la machine |
| Regroupement | HDBSCAN | KMeans : impose un nombre de themes fixe, melange les sujets (silhouette 0,07 contre 0,31 a 0,40 pour HDBSCAN, mesure au TD 5) |
| Ordonnancement | CronJobs k3s | cron systeme : pas decrit en code, pas supervise |
| Infra | Terraform sur k3s | clics dans une console : pas reproductible, pas versionne |
| Hebergement | machine d'Emilien (k3s), accord du jury | Azure (credit Students) : garde en reserve, compare dans `docs/infra.md` |

Les choix et la veille qui les a guides sont detailles dans `docs/architecture.md` et la note
de veille du TD 1. Le modele de regroupement est justifie chiffre dans `docs/mlops.md`.

Couvre : chapitres 1 et 6, critere C7.1.

---

## 3. Integration et livraison continues

**Du commit a l'edition.** La chaine d'integration (`.github/workflows/ci.yml`) se declenche
a chaque push et a chaque pull request. Dans l'ordre : lint (`ruff`, `flake8`), tests
(`pytest` contre un vrai PostgreSQL de service), evaluation du modele sur un instantane de
vecteurs (`src/eval_ci.py`), construction de l'image, scan de secrets (`gitleaks`) et de
l'image (`trivy`), puis publication de l'image sur `ghcr.io`. La publication ne part jamais
depuis une pull request : le code doit d'abord etre relu et fusionne.

**Ce qui bloque.** La branche `main` est protegee : le check `build-and-test` est exige et
le `push --force` est interdit. Une CI rouge (un test qui casse, une regle de lint, un
secret detecte, une CVE critique, une degradation des themes au-dela des seuils) empeche la
fusion, donc le deploiement.

**Le delai mesure.** Le temps entre un commit et une edition qui l'utilise se decompose : CI
(build et tests) de quelques minutes, puis la prochaine edition programmee a 7 h. Le detail
et la mesure sont dans `docs/ci-cd.md`.

Couvre : chapitre 2, critere C7.2.

---

## 4. Les donnees, en continu

**La collecte au fil de la journee.** Toutes les 30 minutes, les 168 sources principales
sont lues (environ 60 a 95 s, sans erreur reseau en marche normale). Une source qui echoue
trois fois de suite est endormie et sa source de secours prend le relais
(`src/sources_state.py`, colonne `acces_secours` de `sources.csv`). La reponse brute est
sauvegardee compressee avant tout parsing, pour pouvoir rejouer. Le pipeline est idempotent :
deux passages sur le meme flux ne creent pas de doublon (cle d'unicite par URL canonique),
prouve par `tests/test_db.py`.

**Le nettoyage et la qualite.** Quatorze regles d'exclusion documentees (`src/rules.py`,
R01 a R14) retirent les articles sans titre, trop vieux, hors sujet, en double approche
(Jaccard des titres superieur ou egal a 0,8). Un rapport de qualite quotidien
(`src/report.py`) et six controles bloquants (`src/controls.py`) mesurent le taux de rejet
par source, la fraicheur, les dates estimees. Chaque regle est justifiee par ses faux
positifs reels dans `docs/qualite.md`.

**La conformite.** Pas de donnees personnelles : la gazette ne traite que des titres et des
liens publics. Les conditions des sources sont respectees (`robots.txt`, extrait limite a
200 caracteres, texte integral jamais stocke). La retention est ecrite : le brut expire a
7 jours (CronJob `purge`), les editions sont archivees en fichiers statiques.

**Le contrat de donnees et la tracabilite.** Un contrat (schema, fraicheur, retention) et un
dictionnaire des champs sont dans `docs/donnees.md`. La tracabilite est complete : d'un titre
de l'edition, on remonte par `run_id`, `source_id` et la regle appliquee jusqu'au flux
d'origine et a sa reponse brute.

Couvre : chapitre 3, critere C7.3.

---

## 5. Le modele

**Le regroupement.** Les titres d'une journee sont plonges en vecteurs par un modele
d'embeddings multilingue (fastembed, ONNX, en cache dans la base : 2 min 16 au premier run,
11 s ensuite), puis regroupes par HDBSCAN (`min_cluster_size=5`, `min_samples=2`). Chaque
theme est nomme par les termes les plus distinctifs de ses titres (c-TF-IDF), accents gardes.
Un run type donne une trentaine de themes et une silhouette d'environ 0,34.

**L'evaluation et les versions.** Chaque run est evalue (silhouette, part de bruit, nombre de
themes, un echantillon relu a la main) contre les seuils de `config/evaluation.yaml`. Tout est
trace dans la base (`runs`, `versions_modele`) : donnees, parametres, metriques, artefacts.

**La promotion et le retour arriere.** Un run candidat est promu seulement s'il passe les
seuils ; sinon il est recale et la version en production reste en service. Le retour arriere
est teste (`python -m src.registry retour-arriere`), avec un aller-retour prouve
v7 vers v6 vers v7. La production est toujours lue depuis le registre, jamais le dernier run
quel qu'il soit, ce qui a corrige un incident ou des runs de test etaient passes en edition.

**La surveillance dans le temps.** Les metriques du modele sont suivies sur 30 jours dans le
tableau de bord. Une regle de derive (`modele recale ou en derive deux jours de suite`)
declenche la revue. La fiche modele est dans `docs/fiche-modele.md`.

Couvre : chapitre 4, critere C7.4.

---

## 6. Exploitation et supervision

**Le tableau de bord.** `scripts/gen_dashboard.py` genere le tableau de bord Grafana
(`terraform/grafana/la-gazette.json`), provisionne et verrouille (`allowUiUpdates: false`) :
il se modifie dans git, pas dans l'interface. Il montre des metriques metier (edition du
jour, fraicheur, volumes, rejets par regle, heure de parution, SLO) et techniques (CPU,
memoire, disque par node-exporter, taille de la base). Son chargement et ses 31 panneaux
sont verifies par capture.

**Les alertes.** Trois alertes provisionnees (`terraform/grafana/alerting.yaml`) : edition
non publiee a 7 h 30, aucune collecte reussie depuis 2 h, modele recale deux jours de suite.
Chacune porte un lien vers sa fiche du runbook. Elles ont ete prouvees de bout en bout :
Grafana branche sur une base vide, les deux premieres passent en alerte et le message arrive
sur le webhook ; la base rebranchee, les deux levees arrivent environ 1 min 45 plus tard.

**Les incidents et la sauvegarde.** Le journal de bord (`docs/journal.md`) garde chaque
incident et son correctif (titres de test en edition, parametres factices promus par un
test). Une sauvegarde nocturne (`pg_dump`, CronJob `backup`, 14 gardees) est restaurable, et
la restauration a ete prouvee : 336 lignes, table supprimee, restauration, le compte revient
a 336. La procedure est dans `docs/runbook.md`.

**Les ressources et leur acces.** Les limites memoire de chaque etape sont declarees dans k3s
et argumentees par la mesure (`docs/infra.md`). L'acces est restreint : secrets hors du
depot, base non exposee, role PostgreSQL de lecture seule pour Grafana, tableau de bord non
ouvert anonymement, edition publique en lecture seule.

Couvre : chapitre 5, critere C8.1.

---

## 7. L'infrastructure en code

**Ce qui est decrit.** Depuis le TD 3, tout ce qui fait tourner la gazette est en Terraform
(`terraform/`) : base, ordonnancement, edition, supervision, alertes, roles. Rien n'est
clique. Les tableaux de bord sont exportes en JSON et provisionnes ; les alertes sont des
regles en YAML ; les images sont epinglees a une version exacte.

**La reconstruction de zero et son temps.** Une commande reconstruit l'ensemble sur la
machine de production, par-dessus les dossiers de donnees crees une fois. La procedure, ecrite
pour quelqu'un qui ne sait rien, est dans `docs/deploiement.md`. La reconstruction
chronometree et faite par une autre equipe est le livrable du TD 9 (voir limites).

**Les secrets.** Jamais commites, jamais dans une image : injectes par l'environnement via un
fichier `.env` ignore par git (`.env.example` documente chaque variable), convertis en
variables Terraform par `bin/tf`, et stockes dans des Secrets Kubernetes. L'etat Terraform,
qui contient les mots de passe, est en `600` et ignore par git.

**La derive et le cout.** La verification que ce qui tourne est ce qui est decrit se fait par
`terraform plan` (un ecart signale une modification a la main). L'hebergement sur la machine
d'Emilien, avec l'accord du jury, coute 0 euro ; le credit Azure reste en reserve. L'inventaire
et l'optimisation chiffree sont dans `docs/infra.md`.

Couvre : chapitre 6, critere C8.2.

---

## 8. Resultats mesures

| Objectif | Cible | Mesure | Tenu |
|---|---|---|---|
| Edition publiee le matin | avant 7 h 30, 95 % des jours | SLO suivi sur le tableau de bord | suivi en continu |
| Fraicheur des articles | moins de 24 h | panneau SLO, objectif 0 article plus vieux | suivi en continu |
| Couverture territoriale | 101 departements | 101 sur 101 dans `sources.csv` | oui |
| Qualite du regroupement | silhouette correcte | environ 0,34 (HDBSCAN contre 0,07 KMeans) | oui |
| Secrets dans le depot | zero | `gitleaks` bloquant en CI | oui |
| CVE critiques de l'image | zero | `trivy` bloquant en CI | oui |
| Cout d'hebergement | minimal | 0 euro (machine d'Emilien, accord du jury) | oui |
| Reproductibilite | tout en code | 100 % Terraform depuis le TD 3 | oui |

La chaine d'integration compte 102 tests automatises. L'image (767 Mo) tourne avec un systeme
de fichiers en lecture seule et un utilisateur non root.

Couvre : chapitres 5 a 7, criteres C8.1 et C8.2.

---

## 9. Limites, risques, recommandations

**Ce qui dependrait d'une seule machine.** La production tourne sur la machine personnelle
d'Emilien : la gazette depend de sa disponibilite et de son reseau, et l'URL n'est publique
que si la machine l'est. Recommandation : pour une mise en service durable, basculer sur Azure
(decrit en reserve dans `docs/infra.md`), ce qui donne une URL independante et une sauvegarde
de base geree.

**Le chiffrement en transit cote edition.** Les flux des sources sont tous en HTTPS (212 URL
sur 212). En revanche l'edition est servie en HTTP sur un NodePort interne (30080) : il
faudrait un terminaison TLS (reverse proxy, certificat) avant toute exposition publique. La
base n'est jointe qu'a l'interieur du cluster (`sslmode: disable` sur le reseau prive k3s).
A verifier et ecrire au TD 9 : chiffrement au repos de la base et des sauvegardes selon le
disque de l'hote.

**La reconstruction chronometree et la derive.** La reconstruction de zero mesuree, faite par
une autre equipe, et la revue planifiee de la derive et des secrets sont le coeur du TD 9,
porte par Emilien ; a la date de ce rapport elles sont en cours.

**La relecture du modele.** L'evaluation automatique est doublee d'une relecture humaine d'un
echantillon (`python -m src.registry relecture`) : elle doit etre faite regulierement, pas
seulement a la mise en place.

**L'equipe.** A deux, la charge de supervision repose sur peu de personnes ; le runbook et le
journal de bord servent justement a ce qu'un seul membre puisse retablir le service.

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
| 4 | C7.2 | Tests automatises integres | 3 | `tests/`, etape Tests de la CI |
| 5 | C7.2 | Erreurs humaines reduites par l'automatisation | 3, 7 | CI, `.env` hors depot, `terraform/` |
| 6 | C7.3 | Automatisation, gestion efficace des donnees | 4 | `src/collect.py`, `src/clean.py` |
| 7 | C7.3 | Qualite, securite, conformite garanties | 4 | `src/rules.py`, `src/controls.py`, `docs/qualite.md` |
| 8 | C7.3 | Alignes avec la gouvernance | 4 | `docs/donnees.md` (contrat, dictionnaire, tracabilite) |
| 9 | C7.4 | Modeles supervises, evalues, deployes | 5 | `src/evaluation.py`, `src/themes_run.py` |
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
