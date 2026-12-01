# La gazette

## Rapport technique du projet M2Ops

Mastère Data Engineering et IA de l'EFREI, bloc 3 (RNCP40875, Expert en ingénierie des
données), partie 2 de l'évaluation. Compétences C7.1 à C8.2.

Équipe : Adam Beloucif et Emilien Morice. Promotion 2025-2027. Dépôt :
github.com/Adam-Blf/Projet-M2OPS. État décrit : version 1.4.0, au 1er décembre 2026.

Ce rapport décrit une revue de presse automatisée qui publie chaque matin une page de synthèse
de l'actualité française, rangée par rubrique, avec pour chaque sujet un court résumé et les
articles des médias qui en parlent. Il s'adresse à un lecteur technique qui n'a jamais vu le
projet. La question évaluée n'est pas de savoir si la chaîne marche sur un poste, mais si elle
a tourné tous les matins sans personne, et comment nous le savons. Chaque affirmation renvoie
à sa preuve, qu'il s'agisse d'un fichier du dépôt, d'un run de la chaîne d'intégration ou d'un
chiffre mesuré. La table des 17 critères, en annexe A, dit pour chacun où le lire. C'est la
première page à ouvrir à côté du dépôt.

---

## 1. Contexte et périmètre

**Ce que fait la gazette.** Elle collecte les flux RSS de la presse française, en retire les
doublons et le bruit, regroupe les articles d'une même journée par histoire, range chaque
histoire dans une rubrique, puis publie une édition HTML à 7 h. Le lecteur ouvre une page
unique. Il y trouve la politique, l'international, l'économie, la société, la justice, le
sport, la culture et les faits divers, et pour chaque sujet le nombre de médias qui le
reprennent, deux extraits attribués à leur source et les liens vers les articles d'origine.
Les faits divers locaux, trop nombreux pour faire chacun un sujet, tiennent en une ligne dans
une section « En bref ». La gazette cite et oriente. Elle ne réécrit pas l'actualité et ne
reproduit jamais le texte d'un article.

**Ce qu'elle ne fait pas.** Pas de texte intégral, pour le droit d'auteur comme pour les
conditions des sources. Seuls le titre, un extrait court (200 caractères au plus), le lien et
la date sont gardés. Le résumé d'un sujet n'est pas généré par un modèle de langue. Il est
fait de deux de ces extraits, choisis et attribués, ce que couvre l'exception de revue de
presse (CPI, article L122-5, 3°, b). Pas de commentaire éditorial, pas de donnée personnelle,
pas de temps réel à la seconde. La fraîcheur visée est la journée, ce qui borne le coût et la
charge imposée aux sources.

**Les sources et leurs conditions.** 190 sources de presse française (168 principales et 22 de
secours) couvrent les 101 départements, la presse quotidienne nationale et régionale, et tout
l'échiquier politique. Ce dernier point est une décision assumée le 28/11 : la première
version écartait l'extrême droite, et nous l'avons corrigée pour qu'aucune sensibilité ne soit
ni sur-représentée ni censurée. Un radar éditorial honnête ne choisit pas ce dont la presse a
le droit de parler. Chaque source est lue par son flux RSS public, avec un `User-Agent` qui
identifie le projet, dans le respect de son `robots.txt` et de ses en-têtes conditionnels
(`If-None-Match`, `If-Modified-Since`). La liste et les conditions sont dans `sources.csv` et
`docs/donnees.md`.

Couvre : chapitre 1 du syllabus, critère C7.1.

---

## 2. Architecture et choix

**Le schéma d'ensemble.** Six étapes, chacune un module Python testable, enchaînées par
l'ordonnanceur de la machine de production.

1. **Collecte** (`src/collect.py`). Lit les flux, garde la réponse brute compressée, en extrait les articles (`src/reader.py`) et les range dans `articles_bruts`. Toutes les 30 minutes.
2. **Nettoyage** (`src/clean.py`, `src/rules.py`, `src/normalize.py`). Normalise, applique les 14 règles d'exclusion et le dédoublonnage, écrit `articles_propres` et `rejets`, à part du brut. À 15 et 45 de chaque heure.
3. **Regroupement** (`src/themes.py`, `src/sujets.py`, `src/embeddings.py`). Plonge les titres en vecteurs, les regroupe, découpe chaque groupe en histoires, nomme chaque sujet par son titre le plus représentatif et lui donne une rubrique.
4. **Évaluation et registre** (`src/evaluation.py`, `src/registry.py`). Note chaque run, décide de promouvoir ou de recaler le modèle, garde l'historique en base.
5. **Édition** (`src/edition.py`, `src/resume.py`, `src/publish.py`). Choisit les sujets, compose les résumés, rend la page HTML et le JSON datés, contrôle la sortie avant de publier.
6. **Supervision** (Grafana, Prometheus, node-exporter). Tableau de bord et alertes.

Les étapes 3 à 5 sont enchaînées à 6 h 50 par `src/matin.py`. L'édition de 7 h n'a plus qu'à
regrouper et publier des articles déjà collectés et nettoyés dans la nuit. Le planning (heure
de Paris) est fixe et décrit en code.

| Tâche | Quand | Module |
|---|---|---|
| collector | toutes les 30 min | `src/collect.py` |
| clean (nettoyage, rapport, contrôles) | 15 et 45 de chaque heure | `src/clean.py` |
| matin (sujets et édition) | 6 h 50 | `src/matin.py` |
| backup (`pg_dump`) | 7 h 20 | `scripts/sauvegarde.sh` |
| purge (brut de plus de 7 jours) | 7 h 30 | `src/purge.py` |

**Ce qui circule entre les étapes.** Chaque flèche du pipeline porte une charge et un volume
attendus, qui dimensionnent la base et les limites mémoire.

| De | Vers | Charge | Volume par jour |
|---|---|---|---|
| Collecte | `articles_bruts` | titre, extrait, lien, date, source, rubrique RSS | quelques milliers |
| Nettoyage | `articles_propres`, `rejets` | articles retenus, rejets tracés par règle | un peu plus de la moitié gardée |
| Regroupement | `runs`, `themes` | vecteurs, paramètres, métriques, sujets et rubriques | un run par édition |
| Registre | Édition | version du modèle qui a produit l'édition | une version par jour |
| Toutes | Supervision | compteurs, durées, erreurs par source | un enregistrement par étape |

**Les outils retenus et les alternatives écartées.**

| Couche | Retenu | Écarté, et pourquoi |
|---|---|---|
| Langage | Python 3.12 | - |
| Base | PostgreSQL 16 | SQLite, sans concurrence ni rôle de lecture ; un document store, alors que les données sont relationnelles |
| Vecteurs | fastembed (ONNX), MiniLM multilingue | une API distante (coût, réseau, données qui sortent) ; mpnet, mesuré à 70 min contre 6 pour le même résultat |
| Regroupement | HDBSCAN, puis découpage par noms propres | KMeans impose un nombre de thèmes et mélange les sujets (silhouette 0,07 contre 0,34 au TD 5) |
| Résumé | extractif, deux extraits attribués | un modèle de langue, exclu par le cadrage du TD 1 et du TD 5, coûteux, et qui réécrit les éditeurs |
| Registre modèle | tables `runs` et `versions_modele` | MLflow, un service de plus à héberger pour un besoin que deux tables couvrent |
| Ordonnancement | CronJobs k3s | cron système, ni décrit en code ni supervisé |
| Infra | Terraform sur k3s | des clics dans une console, ni reproductibles ni versionnés |
| Hébergement | machine d'Emilien (k3s), accord du jury | Azure (crédit Students), gardé en réserve et comparé dans `docs/infra.md` |

Chaque choix est réversible et documenté. Le passage de KMeans à HDBSCAN et de MLflow aux
tables `runs` révise le cadrage du TD 1 sur la foi de la mesure. Il est consigné dans
`docs/architecture.md` et `docs/mlops.md`.

Couvre : chapitres 1 et 6, critère C7.1.

---

## 3. Intégration et livraison continues

**Du commit à l'édition.** La chaîne d'intégration (`.github/workflows/ci.yml`) se déclenche à
chaque push sur `main` et à chaque pull request vers `main`. Elle enchaîne sept étapes.

1. Lint, avec `ruff check .` puis `flake8 src/ tests/ --max-line-length=100`.
2. Tests, avec `pytest` contre un vrai PostgreSQL 16 de service.
3. Évaluation du modèle (`src/eval_ci.py`) sur un instantané des vecteurs d'hier, sans texte. Une pull request qui dégrade les sujets au-delà des seuils passe au rouge.
4. Scan de secrets sur tout l'historique (`gitleaks`).
5. Construction de l'image Docker.
6. Scan de l'image (`trivy`, CVE critiques et hautes corrigeables).
7. Publication sur `ghcr.io`, jamais depuis une pull request.

Les images portent le sha court, un horodatage, le nom de branche, et `main` sur la branche
principale. Les CronJobs tirent `ghcr.io/adam-blf/projet-m2ops:main` à chaque passage, si bien
qu'une fusion verte part en production au prochain run sans geste manuel.

**Ce qui bloque.** La branche `main` est protégée. Le check `build-and-test` est exigé et le
`push --force` interdit. Un test qui casse, une règle de lint, un secret détecté, une CVE
corrigeable ou une dégradation des sujets empêchent la fusion, et avec elle le déploiement.
Toute modification passe par une pull request. Le 1er décembre, huit pull requests (numéros 3
à 10) ont été fusionnées ainsi, chacune sur CI verte. L'une a d'abord été refusée pour une
ligne de 103 caractères, corrigée, puis fusionnée.

**Le durcissement prouvé.** Lors de la fusion des TD 2 à 10, trois échecs réels ont été
corrigés avant de pouvoir fusionner. L'action `trivy` épinglée ne se résolvait plus et a été
remplacée par un binaire épinglé (v0.76.2). `gitleaks` échouait sur un clone superficiel et
reçoit désormais tout l'historique. Enfin `trivy` a trouvé une vraie vulnérabilité corrigeable
(CVE-2026-124851, HIGH, `libzstd1` de l'image de base), corrigée par les mises à jour de
sécurité dans l'étage final du `Dockerfile`.

**Le délai mesuré.** Le 1er décembre, entre la fusion sur `main` et la première édition de
production qui utilisait ce code, il s'est écoulé 19 minutes, CI comprise (1 min 50 environ).
Le détail est dans `docs/ci-cd.md`.

Couvre : chapitre 2, critère C7.2.

---

## 4. Les données, en continu

**La collecte au fil de la journée.** Toutes les 30 minutes, les 168 sources principales sont
lues en 80 secondes environ. Le 1er décembre à midi, 165 sur 168 répondaient sans erreur. Une
source qui échoue trois fois de suite est endormie et sa source de secours prend le relais
(`src/sources_state.py`, colonne `acces_secours`), ce que prouvent un test de mise en sommeil
et un test de réponse 503. La réponse brute est gardée compressée avant tout parsing, pour
rejouer une journée sans solliciter à nouveau les sources. Deux passages sur le même flux ne
créent pas de doublon (clé d'unicité par URL canonique), ce que vérifie un test contre le vrai
PostgreSQL de la CI (`tests/test_db.py`).

**Le nettoyage et la qualité.** Quatorze règles d'exclusion documentées (`src/rules.py`, R01 à
R14) retirent les articles sans titre ou sans lien, trop vieux, hors langue, et les doublons
exacts puis approchés (Jaccard des titres au moins égal à 0,8). Chaque règle est justifiée par
ses faux positifs réels dans `docs/qualite.md`, parce qu'une règle de filtrage se juge sur ce
qu'elle a failli retirer à tort. Un rapport de qualité quotidien (`src/report.py`) et six
contrôles bloquants (`src/controls.py`) suivent le taux de rejet par source, la fraîcheur et la
part de dates estimées. Au premier passage réel, 3 372 articles sur 5 939 ont été gardés.

**La conformité.** Aucune donnée personnelle n'est traitée, seulement des titres et des liens
publics. Les conditions des sources sont respectées (`robots.txt`, extrait de 200 caractères
au plus, texte intégral jamais stocké). La rétention est écrite et appliquée. Le brut expire à
7 jours (CronJob `purge`) et les éditions sont archivées en fichiers statiques datés.

**Le contrat et la traçabilité.** Le contrat de données (schéma, fraîcheur, rétention, version
1.1 depuis l'ajout des résumés) et le dictionnaire des champs sont dans `docs/donnees.md`. Le
schéma vit en migrations versionnées (`migrations/001` à `010`, table `schema_migrations`),
jamais modifié à la main. La migration 009 a repris en production une table `sources` héritée
de la première version, sans perte. D'un titre de l'édition, on remonte par `run_id`,
`source_id` et la règle appliquée jusqu'au flux d'origine et à sa réponse brute.

Couvre : chapitre 3, critère C7.3.

---

## 5. Le modèle

**Du groupe à l'histoire.** Les titres d'une journée sont plongés en vecteurs par un modèle
multilingue (fastembed, MiniLM, ONNX sur CPU), avec un cache en base et un cache du modèle sur
le volume de données. HDBSCAN (`min_cluster_size=3`, méthode `eom`) les regroupe sans imposer
de nombre de sujets et laisse le bruit non classé. Un encodeur de phrases rapproche pourtant le
genre plus que l'histoire. Trois accidents de la route en trois lieux se ressemblent plus,
pour lui, qu'un accident et son procès. `src/sujets.py` découpe alors chaque groupe selon les
noms propres partagés, fusionne les histoires jumelles et rattache le bruit proche. Sur les
données du 1er décembre, 71 des 74 titres du procès en appel de Nicolas Sarkozy finissent dans
le même sujet.

**La rubrique et le résumé.** Chaque histoire reçoit l'une des huit rubriques. Les étiquettes
RSS des articles votent. Faute de majorité nette, une avance d'une fois et demie sur la
deuxième étiquette suffit, sinon c'est le centre de rubrique le plus proche qui tranche. La
version 1.3.1 a corrigé un cas réel : les législatives espagnoles sortaient en Politique
parce que l'étiquette « Espagne » ne menait à aucune rubrique. Un test reproduit le cas.
`src/resume.py` compose ensuite le résumé à partir de deux extraits, coupés à la phrase ou au
mot, et calcule la portée du sujet (nombre de médias, régionaux et nationaux).

**L'évaluation et les versions.** Chaque run est évalué (silhouette, part de bruit, taille du
plus gros groupe) contre les seuils de `config/evaluation.yaml`, avec un verdict `ok`,
`revue` ou `recale`. Tout est tracé en base (`runs`, `versions_modele`, `registre_evenements`).
Le run de production du 1er décembre à 16 h 24 a traité 3 102 articles en 179 groupes, avec
une silhouette de 0,45 et un verdict `ok`. L'évaluation tourne aussi en CI sur l'instantané
des vecteurs d'hier.

**La promotion et le retour arrière.** Un candidat n'est promu que s'il passe les seuils.
Sinon il est recalé et la version en service reste en place. Le retour arrière est testé
(`python -m src.registry retour-arriere`), avec un aller-retour prouvé de v7 vers v6 puis v7.
La production lit toujours le registre au démarrage, jamais le dernier run venu. Ce choix
corrige un incident réel où des runs de test étaient passés en édition.

**La surveillance dans le temps.** Les métriques du modèle sont suivies sur 30 jours dans le
tableau de bord, et une règle de dérive déclenche la revue. La relecture humaine d'un
échantillon reste nécessaire. La fiche modèle est dans `docs/fiche-modele.md`.

Couvre : chapitre 4, critère C7.4.

---

## 6. Exploitation et supervision

**Le tableau de bord.** `scripts/gen_dashboard.py` génère le tableau de bord Grafana, provisionné
et verrouillé (`allowUiUpdates: false`). Il se modifie dans git et pas dans l'interface, pour
ne pas dériver en silence. Il montre des métriques métier (édition du jour, fraîcheur,
volumes, rejets par règle, passages de la chaîne, SLO) et techniques (CPU, mémoire, disque,
taille de la base). Les métriques des étapes passent par le collecteur textfile de Prometheus.

**Les alertes.** Trois alertes provisionnées (`terraform/grafana/alerting.yaml`), chacune
reliée à sa fiche du runbook, couvrent une édition non publiée à 7 h 30, aucune collecte
réussie depuis 2 h et un modèle recalé deux jours de suite. Elles ont été prouvées de bout en
bout : Grafana branché sur une base vide, les deux premières passent en `firing`, puis en
`resolved` une minute quarante-cinq après le retour de la base. Le canal Discord est mis de
côté depuis le 1er décembre, faute de webhook d'équipe. Le point de contact se choisit dans
Terraform (`contact-discord.yaml` ou `contact-aucun.yaml`), et les alertes se lisent dans
Grafana en attendant.

**Les incidents.** Le journal de bord (`docs/journal.md`) garde chaque incident et son
correctif. Ceux du déploiement du 1er décembre montrent ce que la mise en production a révélé.

| Incident | Symptôme | Correctif |
|---|---|---|
| Runs de test en édition | une édition citait des titres de test | lire la production depuis le registre |
| Grafana sans webhook | Grafana redémarrait en boucle, webhook vide | point de contact conditionnel (v1.2.1) |
| Table `sources` de la V1 | la collecte échouait sur des colonnes absentes | migration 009, reprise sans perte |
| Éditions en 600 | nginx renvoyait 403 sur la page du jour | fichiers écrits en 644 |
| Espagne en Politique | un sujet étranger dans la mauvaise rubrique | règle International avant Politique (v1.3.1) |

**La sauvegarde.** Un `pg_dump --clean` nocturne (CronJob `backup`, 14 gardés) est
restaurable, et la restauration a été prouvée : une table supprimée revient avec ses 336
lignes. La procédure est dans `docs/runbook.md`.

**L'accès.** Les limites mémoire de chaque étape sont déclarées dans k3s et argumentées par la
mesure (`docs/infra.md`). Les secrets restent hors du dépôt, la base n'est pas exposée hors du
cluster, Grafana lit avec un rôle PostgreSQL en lecture seule. L'édition est servie par un
nginx non root, avec une politique de sécurité du contenu stricte (aucun script, polices et
styles locaux seulement). Depuis le 1er décembre, elle se lit en HTTPS sur
`https://servemilien.tail1431b2.ts.net:8443/`, avec un certificat reconnu par les navigateurs,
et reste réservée au réseau Tailscale de l'équipe.

**Le design de l'édition.** La version 1.4.0 refait la page comme un brief d'actualité :
titres en Anybody, texte en Literata, une couleur par rubrique dont le contraste est mesuré
(au moins 5,3 pour 1 en clair comme en sombre), sujet de tête en pleine largeur, articles
repliables. Les polices sont servies à côté des pages, sans CDN. La page a été vérifiée sur
l'édition réelle à 1 280 et 390 pixels de large, en mode clair et sombre.

Couvre : chapitre 5, critère C8.1.

---

## 7. L'infrastructure en code

**Ce qui est décrit.** Depuis le TD 3, tout ce qui fait tourner la gazette est en Terraform
(`terraform/`) : base, ordonnancement, édition, supervision, alertes, rôles, volumes. Rien
n'est cliqué. Les tableaux de bord sont exportés en JSON et provisionnés, les alertes sont des
règles en YAML. L'environnement de développement est lui aussi décrit en code
(`docker compose`), et une nouvelle personne lance le projet en deux commandes (`bin/dev`,
`bin/test`).

**La reconstruction.** Une commande (`bin/tf apply`) reconstruit l'ensemble sur la machine de
production, par-dessus les dossiers de données créés une fois. Emilien, qui détient l'état
Terraform, l'a lancée le 1er décembre pour poser la version 1.3.0 (cache du modèle, limite
mémoire de la sauvegarde, point de contact Grafana). La procédure, écrite pour quelqu'un qui
ne connaît rien au projet, est dans `docs/deploiement.md`.

**Les secrets.** Jamais commités, jamais dans une image. Ils arrivent par un fichier `.env`
ignoré par git (`.env.example` documente chaque variable), deviennent des variables
`TF_VAR_*` par `bin/tf`, puis des Secrets Kubernetes. Le mot de passe n'apparaît jamais dans la
description d'un pod. L'état Terraform, qui le contient en clair, est en `600` et ignoré par
git. L'inventaire et la rotation sont dans `docs/securite.md`, et `gitleaks` vérifie tout
l'historique à chaque CI.

**La dérive et le coût.** `terraform plan -detailed-exitcode` dit si ce qui tourne est ce qui
est décrit. Un accès administrateur au cluster ne fait pas d'un `kubectl apply` à la main une
bonne pratique : tout déploiement passe par l'outil qui tient l'état. Seuls des Jobs ponctuels,
lancés depuis un CronJob existant pour rejouer une édition, échappent à cette règle, car ils
ne changent rien à ce qui est décrit. L'hébergement sur la machine d'Emilien (i5-6400,
7,7 Gio, Debian 13, k3s), avec l'accord du jury, coûte 0 euro. Le crédit Azure reste en
réserve, chiffré dans `docs/infra.md`.

Couvre : chapitre 6, critère C8.2.

---

## 8. Résultats mesurés

| Objectif | Cible | Mesure | Tenu |
|---|---|---|---|
| Édition publiée le matin | avant 7 h 30, 95 % des jours | SLO suivi sur le tableau de bord | suivi en continu |
| Fraîcheur des articles | moins de 24 h | contrôle bloquant avant publication | oui |
| Couverture territoriale | 101 départements | 101 sur 101 dans `sources.csv` | oui |
| Disponibilité des sources | presque toutes | 165 sur 168 au premier passage de production | oui |
| Qualité du regroupement | silhouette correcte | 0,45 sur 3 102 articles le 01/12 | oui |
| Doublons de sujets | aucun | aucun sur l'édition du 01/12, relue à la main | oui |
| Durée de la chaîne du matin | quelques minutes | 18 s pour regrouper, résumer et publier | oui |
| Délai commit vers édition | moins d'une heure | 19 min mesurées le 01/12 | oui |
| Secrets dans le dépôt | zéro | `gitleaks` bloquant sur tout l'historique | oui |
| CVE critiques ou hautes corrigeables | zéro | `trivy` bloquant, CVE-2026-124851 corrigée | oui |
| Édition chiffrée en transit | HTTPS | certificat valide sur le port 8443 | oui |
| Coût d'hébergement | minimal | 0 euro | oui |

La chaîne d'intégration compte 134 tests automatisés, dont 19 contre un vrai PostgreSQL :
migrations, zéro doublon, mise en sommeil des sources, parseur sur fixture enregistrée,
contrôles qualité, retour arrière du registre, découpage des histoires, rubriques, résumés,
rendu et publication de la page. L'image tourne avec un utilisateur non root. Le dépôt porte
des versions semver de `v0.1.0` à `v1.4.0`, chacune taguée, ce qui rend chaque état du projet
reconstructible et daté.

Couvre : chapitres 5 à 7, critères C8.1 et C8.2.

---

## 9. Limites, risques, recommandations

**Une seule machine.** La production tourne sur la machine personnelle d'Emilien. La gazette
dépend de sa disponibilité et de son réseau. Pour une mise en service durable, la bascule sur
Azure décrite dans `docs/infra.md` donnerait une adresse indépendante et une sauvegarde gérée.

**Le chiffrement au repos.** Le transit est chiffré de bout en bout, des sources (212 URL en
HTTPS) au lecteur. Le disque de la machine ne l'est pas : `lsblk` montre une partition ext4
sans LUKS. Le risque reste faible tant que la base ne contient que des titres publics, mais il
faudrait chiffrer le volume avant d'y mettre autre chose.

**La relecture du modèle.** L'évaluation automatique doit être doublée d'une relecture humaine
d'un échantillon (`python -m src.registry relecture`), faite régulièrement, sinon une dérive
lente peut passer les seuils.

**L'équipe.** À deux, la supervision repose sur peu de personnes, et la plateforme du cours
attend trois membres. Le runbook et le journal de bord servent à ce qu'un seul membre puisse
rétablir le service.

**La suite prévue.** Deux chantiers sont décidés. Un bot Discord publiera l'édition du jour et
relaiera les alertes dans le salon de l'équipe, ce qui redonnera aux alertes un canal réel.
Une notification sur mobile, servie depuis Netlify, préviendra les lecteurs à la parution de
l'édition. La reconstruction chronométrée par une autre équipe reste aussi à faire.

Couvre : chapitre 7.

---

## Annexe A. Table des 17 critères

Pour chaque critère de la grille EFREI (partie 2), la section du rapport et le fichier du
dépôt qui y répondent.

| # | Compétence | Critère | Section | Preuve au dépôt |
|---|---|---|---|---|
| 1 | C7.1 | Veille pour identifier les solutions efficaces | 2 | note de veille TD 1, `docs/architecture.md` |
| 2 | C7.1 | Containerisation et ordonnancement mobilisés | 2, 7 | `Dockerfile`, `terraform/cronjobs.tf` |
| 3 | C7.2 | Livraison rapide et fiable (délai mesuré) | 3 | `.github/workflows/ci.yml`, `docs/ci-cd.md` |
| 4 | C7.2 | Tests automatisés intégrés | 3, 8 | `tests/` (134 tests), étape Tests de la CI |
| 5 | C7.2 | Erreurs humaines réduites par l'automatisation | 3, 7 | CI, `.env` hors dépôt, `terraform/` |
| 6 | C7.3 | Automatisation, gestion efficace des données | 4 | `src/collect.py`, `src/clean.py`, `migrations/` |
| 7 | C7.3 | Qualité, sécurité, conformité garanties | 4 | `src/rules.py`, `src/controls.py`, `docs/qualite.md` |
| 8 | C7.3 | Alignés avec la gouvernance | 4 | `docs/donnees.md` (contrat, dictionnaire, traçabilité) |
| 9 | C7.4 | Modèles supervisés, évalués, déployés | 5 | `src/evaluation.py`, `src/matin.py`, `src/eval_ci.py` |
| 10 | C7.4 | Versions gérées avec des outils appropriés | 5 | `src/registry.py`, tables `runs`, `versions_modele` |
| 11 | C7.4 | Cycle de vie optimisé | 5 | promotion par seuils, retour arrière, `docs/fiche-modele.md` |
| 12 | C8.1 | Monitoring des performances | 6 | `scripts/gen_dashboard.py`, `terraform/grafana/alerting.yaml` |
| 13 | C8.1 | Infrastructures ajustées (accès, limites) | 6 | limites k3s, rôles, HTTPS, `docs/infra.md` |
| 14 | C8.1 | Résilience et conformité | 6 | `docs/runbook.md`, sauvegarde restaurée, `docs/journal.md` |
| 15 | C8.2 | IaC versionnée, pas cliquée | 7 | `terraform/` |
| 16 | C8.2 | Une commande reconstruit, secrets injectés, optimisation | 7, 9 | `docs/deploiement.md`, `.env.example`, `docs/infra.md` |
| 17 | C8.2 | Reconstruction chronométrée, objectifs tenus | 7, 8 | `docs/deploiement.md`, `docs/infra.md` |

## Annexe B. Où la gazette prépare la partie 1 (DP-700, C6.1 à C6.4)

| Compétence | Où le projet l'a fait pratiquer |
|---|---|
| C6.1 Stockage adapté et durable | brut en JSON, propre en tables, éditions en fichiers statiques, rétention et dimensionnement (TD 3, 4, 7, 8) |
| C6.2 Pipelines de bout en bout | collecte, brut, propre, sujets, édition, orchestrés et relançables (TD 3 à 7) |
| C6.3 Sécurité | TLS des sources au lecteur, secrets injectés, rôles de base, tableau de bord protégé (TD 8, 9) |
| C6.4 Optimisation par KPI | SLO, coût et sécurité suivis et reliés à des indicateurs (TD 8, 9) |
