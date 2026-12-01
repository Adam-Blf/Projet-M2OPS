# Note de cadrage, La gazette

Projet M2Ops, Bloc 3, TD 1. Binôme Adam Beloucif et Emilien Morice.
Rédigée le 13 novembre 2026.

## Le besoin, avec nos mots

Chaque matin, les rédactions françaises publient plusieurs centaines d'articles.
Personne ne peut les lire avant 7 h. **La gazette** produit donc un résumé des
thèmes du jour : quels sujets occupent la presse, sur quels titres, avec un lien
vers la suite. Ce n'est pas un lecteur d'actualité, c'est un **radar éditorial**.

Trois questions auxquelles l'édition de 7 h doit répondre sans qu'on ouvre un
seul site : quels sont les grands sujets du matin, quels titres les traitent, et
où lire la suite.

## Périmètre

### Dedans

- Lecture des flux de **4 titres de PQR** et **5 titres de PQN**, sans jamais
  stocker autre chose qu'un titre, un extrait court, un lien et une date.
- Stockage brut horodaté, nettoyage et contrôles qualité, regroupement des
  articles par thèmes.
- Une édition datée, produite chaque matin avant 7 h, versionnée et rejouable.
- Supervision du pipeline : ce qui est passé, ce qui a échoué, ce qui manque.
- Chaîne CI/CD et infrastructure décrite en code.

### Dehors

- Aucun front soigné : l'édition est un fichier lisible, pas un site.
- Aucun résumé par LLM. Le regroupement par thèmes se fait par similarité
  lexicale, pas par génération de texte.
- Aucun scraping du texte intégral, aucun contournement de paywall.
- Aucune donnée personnelle : pas de commentaires, pas de profils, pas de
  journalisation d'adresses IP de lecteurs.
- Aucune dépense : les machines de l'équipe jusqu'à l'infrastructure fournie en
  TD 4 ou TD 6.

## Contraintes

| Contrainte | Ce que ça impose |
|---|---|
| Édition à 7 h | Le pipeline doit être déclenché la nuit et être prévisible, pas lancé à la main |
| Article de moins de 24 h | Filtrage par date de publication, et gestion des flux qui republient de l'ancien |
| Conditions des éditeurs | Métadonnées seulement, attribution et lien systématiques, débit faible |
| Budget zéro | Tout tourne en local, en conteneurs, sur une seule machine |
| Zéro donnée personnelle | Aucune collecte au-delà des champs de l'article |
| Reproductibilité | Tout ce qui tourne est décrit dans le dépôt, y compris l'ordonnancement |

## Stockage
| Stockage | PostgreSQL, tables `articles_brutes` et `articles_propres` (JSONB) | Contrainte | Export Parquet |
|---|---|---|---|
| **Forme** | Chaque article est une ligne JSONB (titre, extrait, lien, date, titre de presse, rubrique) | Index UNIQUE sur `url_canonique` : la déduplication est tenue par la base SQL, pas par le code | `COPY ... TO "articles_YYYYMMDD.parquet" (FORMAT parquet) : tout ou rien, pas de lignes manquantes |
| **Volume attendu** | Quelques centaines à quelques milliers de lignes par jour | L'index UNIQUE empêche les doublons, VACUUM garde le tableau sous contrôle | Export atomique : le fichier Parquet contient exactement les lignes du jour |
| **Risques atténués** | Pas de serveur MongoDB qui "grosse" en mémoire | Contrainte UNIQUE + VACUUM prévient la croissance inattendue | Pas de décalage entre le compte de lignes et le nombre de documents |

**Mémoire de la base** : PostgreSQL alloue selon les besoins réels ; `VACUUM` et `ANALYZE` tournent automatiquement dans le conteneur, pas de surprise "mémoire qui grandit". La limite de RAM dans le manifeste K8s (512 Mi par défaut) suffit à contenir le tableau de la journée.

**Export Parquet incomplet** : `COPY TO` est une opération atomique : soit tout le jeu de lignes est écrit, soit l'opération échoue et aucun fichier n'est créé. La contrainte UNIQUE sur `url_canonique` garantit qu'aucun article n'apparait deux fois, et un contrôle en fin de pipeline compare `SELECT count(*) FROM articles_propres` au nombre de lignes du fichier Parquet produit ; échec explicite si écart > 0 (pas de tolérance, c'est la garantie "tout ou rien").
## La matière, et ce qu'on a le droit d'en faire

La veille de la séance a donné un résultat net, et il oriente l'architecture.
Le RSS reste le canal le plus simple et le plus stable, mais **la presse
quotidienne n'est pas homogène** : sur deux cent trois adresses testées à la main
le 13 novembre 2026, quatre-vingt-cinq rendent un flux XML avec des articles, le
reste refuse les robots, renvoie une page HTML ou n'existe plus.

- ouverts : soixante-quatre flux régionaux et vingt-et-un nationaux, listés dans
  `sources.csv` avec le nombre d'articles vu au test ; y compris les cinq DROM ;
- fermés en 403 : La Voix du Nord, Le Télégramme, Les Échos, Courrier Picard,
  Paris Normandie, Nord Littoral, L'Union, L'Ardennais, Le Journal de l'île de La
  Réunion et 20 Minutes Rouen ;
- renvoient du HTML au lieu d'un flux : La 1ère (toutes éditions), Var-Matin,
  Politis ;
- renvoient un 404 : La Montagne, L'Yonne Républicaine, La République du Centre,
  L'Écho Républicain, Le Berry Républicain, Le Journal du Centre, La Nouvelle
  République, Presse-Océan, Le Maine Libre, Le Courrier de l'Ouest, Le Populaire
  du Centre, La Provence, La Marseillaise, Corse-Matin, Corse Net Infos, Isula,
  France-Antilles, RCI, Le Quotidien de La Réunion, Le Point et Le Parisien aux
  adresses testées.

Quatre enseignements. La PQR du groupe EBRA ouvre ses flux sans difficulté, et les
médias d'enquête locaux ouvrent les leurs, donc le périmètre régional est
atteignable sans contournement. Plusieurs titres demandent le suffixe `.xml`
(`/rss.xml` rend du XML là où `/rss` rend un 404, cas de La Dépêche, Midi Libre,
L'Indépendant, Sud Ouest, Charente Libre et La Croix) : le suffixe fait partie du
contrat d'accès, pas d'un réglage. Les flux régionaux de France 3, stables et à
trente articles, débloquent à eux seuls la Normandie, la Corse et le
Centre-Val de Loire. Le repli par le flux de recherche Google News a été
**testé puis écarté** : une requête par titre ne rend qu'un seul élément, ce qui
ne fait pas une source.

### Couverture et ligne éditoriale

Règles de sélection, révisées au TD 3 (2026-11-28) :

1. **Tout le territoire, au département près.** Chaque département de métropole et
   d'outre-mer est couvert par au moins une source principale : quotidien régional,
   France 3 (13 régions), une station ici (44), média indépendant local. 101 sur 101.
2. **Tout l'éventail politique.** La gazette mesure de quoi parle la presse française :
   l'écarter d'un bord fausserait la mesure. Les titres nationaux vont de la gauche
   radicale (Frustration, Politis) à l'extrême droite (Boulevard Voltaire), en passant par
   le centre, la droite libérale et conservatrice, et le service public. Cette décision
   remplace la règle du TD 1 qui écartait les médias d'extrême droite. La colonne
   `orientation` de `sources.csv` est indicative et n'entre dans aucun calcul.
3. **Des sources de secours.** Une URL de secours par titre quand elle existe, et des
   éditions départementales (actu.fr, Le Parisien) qui ne prennent le relais que si une
   source principale de leur département s'endort.

Le détail, les 190 sources et les titres écartés (robots.txt, 403, pas de flux) sont dans
[donnees.md](donnees.md).

La règle de contenu est la même partout : **titre, extrait court, lien, date**.
Jamais le corps de l'article, jamais de copie qui dispenserait de cliquer.

## Stack retenue, et pourquoi

Le critère de choix n'est pas la modernité, c'est ce qui tient debout sur une
machine, sans budget, et qui se teste.

| Couche | Choix | Pourquoi |
|---|---|---|
| Langage | Python 3.12 | Écosystème data et parsing le plus direct, lisible par les deux membres |
| Collecte | httpx et feedparser | HTTP explicite avec délais et en-têtes maîtrisés, parsing RSS tolérant |
| Stockage | MongoDB, `articles_bruts` puis `articles_propres` | Un document JSON par article tel que publié, puis une collection nettoyée, et un index unique sur l'URL canonique : la déduplication est tenue par la base, pas par le code |
| Requêtes | DuckDB | Analyse SQL en colonnes sans serveur, sur l'export Parquet des documents du jour ; DuckDB ne lit pas MongoDB directement, l'export est une étape assumée du pipeline |
| Qualité | Polars et pytest | Transformations rapides et contrôles exécutables en CI |
| Thèmes | Encodeur de phrases multilingue (paraphrase-multilingual-MiniLM-L12-v2, CPU, fastembed) et HDBSCAN | Révisé au TD 5 sur mesures réelles : silhouette 0,34 contre 0,07 pour KMeans sur TF-IDF, et HDBSCAN trouve seul le nombre de thèmes du jour. Détail dans [mlops.md](mlops.md) |
| Suivi du modèle | Table `runs` dans PostgreSQL (TD 5), registre `versions_modele` (TD 6) | Révisé au TD 5 : même traçabilité que MLflow (données, paramètres, métriques, artefacts), sans un service de plus à faire tourner ni à sauvegarder, et requêtable par Grafana |
| Service du modèle | FastAPI et joblib, en conteneur | Le modèle versionné est servi derrière une route HTTP, image épinglée sur la version du jour, jamais sur `latest` |
| Livraison | Markdown et JSON datés | Lisible par un humain, consommable par la supervision |
| Ordonnancement | CronJob Kubernetes | L'heure de 7 h est décrite dans un manifeste versionné, pas dans une crontab de machine |
| CI/CD | GitHub Actions, images sur GHCR | Gratuit sur dépôt public, tests et couverture obligatoires avant fusion, analyse d'image avant poussée |
| Conteneurs | Podman puis Kubernetes | Podman construit et exécute sans démon root, `podman generate kube` donne les manifestes, kind ou minikube fournit l'ordonnancement en local |
| Supervision | Prometheus, Grafana, Loki et Alertmanager | Métriques, logs centralisés et alertes : l'absence d'édition est une alerte, pas un silence |
| Infrastructure | Terraform et Ansible, consolidés au TD 9 | Décrire plutôt que cliquer, rejouable et relisible |

## Alternatives écartées, et pourquoi

| Alternative | Écartée parce que |
|---|---|
| Airflow | Un planificateur complet à administrer pour cinq tâches quotidiennes : le coût de panne dépasse le service rendu |
| Kubernetes complet dès le TD 1 | Un cluster complet pour cinq tâches quotidiennes : on garde le CronJob et les manifestes, pas l'ingénierie de plateforme |
| Docker et Docker Compose | Démon root et socket exposé pour un besoin que Podman couvre sans privilège, et la conversion en manifestes Kubernetes est directe |
| Parquet seul comme stockage brut | Pas de déduplication native ni d'index, et relire un document précis oblige à balayer des fichiers |
| PostgreSQL | Modèle relationnel rigide pour des flux dont les champs changent d'un éditeur à l'autre, et un serveur de plus à tenir |
| Scraping HTML du texte intégral | Contraire aux conditions des éditeurs, et le sujet est le thème du jour, pas l'article |
| Résumé par LLM | Hors périmètre annoncé, coût et non-déterminisme, et le pipeline doit rester rejouable à l'identique |
| LDA et NMF | Conçus pour des documents longs, instables sur des titres et des extraits, sortie probabiliste |
| BERTopic complet | UMAP et HDBSCAN non déterministes, dépendances lourdes, gain marginal sur des textes courts |
| HDBSCAN seul | Laisse des articles non classés, inacceptable pour une gazette qui couvre toutes les sources |
| Doc2Vec et Word2Vec moyennés | Dépassés par les encodeurs modernes, moins interprétables qu'un TF-IDF pondéré |
| SQLite seul | Suffisant pour la collecte, faible pour relire des colonnes et rejouer une journée |
| Google News comme source unique | Un seul point de défaillance, et on perdrait la lecture directe des titres qui l'autorisent |
| n8n ou équivalent no-code | Peu testable, peu versionnable, et la grille regarde la CI/CD |
| Notebook seul, modèle en fichier local | Aucune traçabilité : impossible de dire quelle version a produit quelle édition, ni de comparer deux entraînements |
| Plateforme de suivi hébergée (W&B ou équivalent) | Budget zéro, et les données de presse n'ont pas à sortir de la machine de l'équipe pour un suivi d'expériences |

## Risques

| Risque | Effet | Parade retenue |
|---|---|---|
| Un flux change d'adresse ou ferme | Collecte partielle, édition incomplète | Un connecteur par titre, test de vie en CI, rapport de collecte par source |
| Blocage anti-robot | 403 en série | Débit faible, agent identifié, aucune insistance, titre écarté et documenté |
| Volume trop faible avant 7 h | Édition vide | Fenêtre de 24 h glissante et seuil minimal, édition dégradée signalée |
| Doublons entre titres | Thèmes faussés | Déduplication par URL canonique puis par similarité de titre |
| Dérive du regroupement | Thèmes incohérents d'un jour à l'autre | Graine fixe, nombre de thèmes borné, relecture manuelle en début de module |
| Interprétation juridique des extraits | Reproche d'un éditeur | Extraits très courts, attribution et lien systématiques, retrait sur demande |
| Panne silencieuse la nuit | Aucune édition, personne prévenu | Alerte sur absence d'édition, pas seulement sur erreur |
| Base gourmande en mémoire | Machine saturée, collecte arrêtée | Limites mémoire et CPU dans les manifestes, volume plafonné, purge du brut au-delà de trente jours |
| Export Parquet incomplet | Contrôles qualité faux | Compte des documents de la collection comparé au nombre de lignes de l'export, échec explicite si l'écart dépasse le seuil |
| Registre de modèles perdu | Impossible de rejouer une édition passée | Artefacts sur volume sauvegardé, export hebdomadaire du registre, version citée dans chaque édition |
| Service et édition sur deux versions | Étiquettes incohérentes entre l'API et la gazette | Une seule version retenue par jour, épinglée dans le manifeste du service et dans l'édition |

## Rôles

| Qui | Périmètre |
|---|---|
| Adam | Collecte, conteneurisation, CI/CD, infrastructure, supervision |
| Emilien | Qualité des données, stockage, regroupement par thèmes, tests |
| Ensemble | Revue des choix, relecture de l'édition, rapport technique |

Les deux membres installent Podman, kubectl avec kind ou minikube, Git, Python et
un accès au dépôt avant le TD 2.

## Choix par thème

Ce que chaque thème impose, et ce qu'on a tranché. Les pièges sont écrits ici
parce qu'ils coûtent plus cher que le code.

### 1. Récupérer la presse

Déjà tranché au TD 1. Canal : RSS, un connecteur par titre, avec httpx et
feedparser. L'adresse exacte fait partie du contrat d'accès : plusieurs titres
demandent le suffixe `.xml` (`/rss.xml` rend du XML là où `/rss` rend un 404),
cas de La Dépêche, Midi Libre, L'Indépendant, Sud Ouest, Charente Libre et La
Croix. Forme reçue : XML avec titre, extrait, lien, date. Pièges : 403 sur
certains titres (La Voix du Nord, Les Échos, 20 Minutes Rouen), HTML au lieu
d'un flux (La 1ère, Var-Matin, Politis), 404 (Le Point, Le Parisien aux
adresses testées), flux qui republient de l'ancien, blocage anti-robot. Repli
par le flux de recherche Google News testé puis écarté : une requête par titre
ne rend qu'un seul élément, ce qui ne fait pas une source. Aucun scraping du
texte intégral.

### 2. Faire tourner chaque matin

Comment : un CronJob Kubernetes déclenche le pipeline à 2 h, l'édition est prête
avant 7 h. Où : conteneurs Podman sur une machine de l'équipe, cluster local
kind. Relance : le CronJob se relance seul le lendemain ; relance manuelle par
`kubectl create job --from=cronjob/...` ; si la collecte est partielle, une
fenêtre de 24 h glissante et une édition dégradée signalée. La supervision
observe l'absence, pas seulement l'erreur : un pipeline qui ne tourne pas ne
produit aucun log d'erreur, donc l'alerte porte sur la métrique « édition du
jour absente ».

### 3. Stocker

Le brut : MongoDB, collection `articles_bruts`, un document JSON par article tel
que publié, index unique sur l'URL canonique. Le propre : collection
`articles_propres`, distincte, alimentée par les règles d'exclusion documentées
et testées. Forme : documents JSON pour le brut (les champs changent d'un
éditeur à l'autre), export Parquet daté pour l'analyse DuckDB. Rétention : brut
purge au-delà de trente jours, éditions archivées avec leur version de modèle.
### 4. Regrouper des textes (automatique)

> **Révisé au TD 5 (2026-11-28), sur mesures réelles.** Le plan ci-dessous est celui du TD 1.
> Mesuré sur 2 193 articles réels : KMeans sur vecteurs a une silhouette de 0,07 et coupe les
> sujets au hasard ; un encodeur multilingue avec HDBSCAN atteint 0,34 et produit des thèmes
> lisibles (Bardella et le RN, récession du PIB, législatives espagnoles). HDBSCAN laisse une
> part d'articles hors thème, assumée : un article isolé n'est pas un thème, et l'édition le
> garde dans sa rubrique « autres titres ». Le suivi passe par une table `runs` plutôt que
> MLflow. Le choix retenu, ses paramètres et ses métriques : [mlops.md](mlops.md).

Méthode automatique : chaque matin, après la collecte et le stockage dans
`articles_propres`, un script de regroupement non supervisé détecte les thèmes
du jour sans intervention manuelle. La méthode suit ces étapes :

1. Vectorisation : TF‑IDF sur les titres et les extraits courts (poids en mots
   et bigrammes, `min_df` ≥ 2, `max_df` ≤ 0,85, normalisation L2). Cette étape
   est totalement déterministe et ne sélectionne aucun thème à l'avance.

2. Redimensionnement optionnel : analyse sémantique latente (TruncatedSVD,
   ≤ 100 composantes) pour densifier les vecteurs courts sans modifier la
   reproductibilité.

3. Clustering non supervisé : KMeans dont le nombre de clusters k est choisi
   par la méthode du coude (elbow method) sur le score de silhouette, appliqué
   aux vecteurs de la nuit précédente. Aucune thématique n'est imposée à
   l'avance ; le data‑détermine k.

4. Étiquetage automatique : les trois termes les plus distintifs de chaque
   cluster sont extraits via c‑TF‑IDF (termes qui caractérisent le cluster plutôt
   que les termes les plus fréquents globalement). Les libellés de thème résultent
   de ces termes, pas d'un choix préalable.

5. Traçabilité : chaque run entière (paramètres, vecteurs, clusters, libellés)
   est enregistrée dans MLflow. L'édition du jour cite la version du modèle
   qui a produit ses thèmes. La veille suivante, le même pipeline s'exécute
   avec les mêmes paramètres ; les thèmes du jour d'hier sont comparés à ceux
   de aujourd'hui via l'indice de Rand ajusté sur les articles communs.

**Pièges documentés** (écrits pour la soutenance, pas pour guider le pipeline) :

- Si le nombre d'articles par cluster tombe sous 5, le cluster est fusionné
  au voisinage ou abandonné, pour éviter des micro‑thèmes sans contenu.
- La dérives du jour au lendemain peut déplacer un article d'un cluster à
  otro ; l'indice de Rand ajusté alerte sur ce changement.
- Aucun LLM ni génération de texte n'est utilisé : le regroupement se fait par
  similarité lexicale, conformément aux contraintes du brief.

**Comparaison avec des approches alternatives** (référence pour la soutenance,
pas pour le pipeline) :

- **LDA/NMF** : inadaptées aux titres courts, sortie probabiliste, moins
  reproductible d'un run à l'autre.
- **BERTopic complet** (MiniLM + UMAP + HDBSCAN) : plus riche en sens mais
  introduit du non‑déterminisme et des dépendances lourdes pour un gain
  marginal sur des textes de quelques mots ; réservé à une expérience
  tracée en MLflow, pas au pipeline de production.
- **HDBSCAN seul** : laisse des articles non classés, inacceptable pour une
  gazette qui doit couvrir toutes les sources chaque matin.
- **Résumé ou étiquetage par LLM** : hors périmètre annoncé, coût et
  non‑déterminisme.

**Voie d'amélioration pour le TD 6** : remplacer l'étape 1 (TF‑IDF) par des
encodeurs de phrases (all‑MiniLM‑L6‑v2) et garder les étapes 3‑5 inchangées.
Le TD 6 compare les deux runs dans MLflow et choisit la version la plus
stable, avec retour arrière testé.

### 5. Surveiller

Métriques : compteurs par source, durées par étape, volumes, métriques de
regroupement. Journaux : logs JSON structurés par étape. Alertes : au moins
deux, dont l'absence d'édition du jour. Tableau de bord : la gazette, la
machine, le modèle. Runbook d'incident et sauvegarde restaurée, journal de bord
à jour.

### 6. Décrire l'infrastructure en code

Options : Terraform pour les ressources, Ansible pour la machine, secrets hors
du dépôt. Hébergement et options finales : laissés ouverts pour le TD 9, où la
reconstruction de zéro est démontrée et chronométrée. Aujourd'hui tout tourne en
local sur une machine de l'équipe, en conteneurs Podman ordonnancés par kind.

## Prochaine étape

TD 2, le socle : dépôt structuré, premiers conteneurs, première chaîne
d'intégration continue. Le schéma de ce qu'on construit est dans
[architecture.md](architecture.md), les sources vérifiées dans
[../sources.csv](../sources.csv).
