<!-- adam-badges:start -->
<div align="center">

# La gazette

**Un radar editorial de la presse francaise. Chaque matin avant 7 h, une edition dit de quoi parle la presse : les themes du jour, les titres qui les traitent, ou lire la suite.**

[![CI/CD](https://github.com/Adam-Blf/Projet-M2OPS/actions/workflows/ci.yml/badge.svg)](https://github.com/Adam-Blf/Projet-M2OPS/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/tag/Adam-Blf/Projet-M2OPS?sort=semver&label=release&color=001329&style=flat-square)](https://github.com/Adam-Blf/Projet-M2OPS/releases)
[![license](https://img.shields.io/github/license/Adam-Blf/Projet-M2OPS?color=D4A437&style=flat-square)](LICENSE)
[![tests](https://img.shields.io/badge/tests-103%20passed-16a34a?style=flat-square&logo=pytest&logoColor=white)](tests/)
[![couverture TD](https://img.shields.io/badge/TD-1%20%E2%86%92%2010-001329?style=flat-square)](#les-dix-td)

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](migrations/)
[![Docker](https://img.shields.io/badge/Docker-multi--stage-2496ED?style=for-the-badge&logo=docker&logoColor=white)](Dockerfile)
[![k3s](https://img.shields.io/badge/k3s-Kubernetes-FFC61C?style=for-the-badge&logo=kubernetes&logoColor=black)](terraform/)
[![Terraform](https://img.shields.io/badge/Terraform-IaC-7B42BC?style=for-the-badge&logo=terraform&logoColor=white)](terraform/)
[![Grafana](https://img.shields.io/badge/Grafana-supervision-F46800?style=for-the-badge&logo=grafana&logoColor=white)](docs/exploitation.md)
[![Prometheus](https://img.shields.io/badge/Prometheus-metriques-E6522C?style=for-the-badge&logo=prometheus&logoColor=white)](docs/exploitation.md)
[![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-CI%2FCD-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)](.github/workflows/ci.yml)

[![Ruff](https://img.shields.io/badge/lint-ruff-261230?style=flat-square&logo=ruff&logoColor=white)](pyproject.toml)
[![flake8](https://img.shields.io/badge/lint-flake8-306998?style=flat-square)](pyproject.toml)
[![gitleaks](https://img.shields.io/badge/secrets-gitleaks-ff2b2b?style=flat-square)](.github/workflows/ci.yml)
[![trivy](https://img.shields.io/badge/image-trivy-1904DA?style=flat-square&logo=aqua&logoColor=white)](.github/workflows/ci.yml)
[![ghcr.io](https://img.shields.io/badge/image-ghcr.io-001329?style=flat-square&logo=github&logoColor=white)](https://github.com/Adam-Blf/Projet-M2OPS/pkgs/container/projet-m2ops)

[![commits](https://img.shields.io/github/commit-activity/t/Adam-Blf/Projet-M2OPS?color=001329&label=commits&style=flat-square)](https://github.com/Adam-Blf/Projet-M2OPS/commits)
[![last commit](https://img.shields.io/github/last-commit/Adam-Blf/Projet-M2OPS?color=D4A437&style=flat-square&label=dernier%20push)](https://github.com/Adam-Blf/Projet-M2OPS/commits)
[![top language](https://img.shields.io/github/languages/top/Adam-Blf/Projet-M2OPS?style=flat-square&color=001329)](https://github.com/Adam-Blf/Projet-M2OPS)
[![repo size](https://img.shields.io/github/repo-size/Adam-Blf/Projet-M2OPS?style=flat-square&color=D4A437)](https://github.com/Adam-Blf/Projet-M2OPS)
[![visites](https://hits.sh/github.com/Adam-Blf/Projet-M2OPS.svg?style=flat-square&label=visites&color=001329)](https://hits.sh/github.com/Adam-Blf/Projet-M2OPS/)

</div>
<!-- adam-badges:end -->

---

Projet certifiant du Bloc 3 du Mastere Data Engineering et IA de l'EFREI (RNCP40875, Expert en ingenierie des donnees), promotion 2025-2027. Etude de cas « integration et deploiement continus », competences C7.1 a C8.2.

Binome : **Adam Beloucif** ([Adam-Blf](https://github.com/Adam-Blf)) et **Emilien Morice** ([emilien754](https://github.com/emilien754)). Groupe M2-DE2.

La question evaluee n'est pas « ca marche sur mon poste » mais « a-t-il tourne tous les matins sans personne, et comment le savez-vous ».

## Lancer en deux commandes

Pre-requis : Docker et Docker Compose.

```bash
git clone https://github.com/Adam-Blf/Projet-M2OPS.git && cd Projet-M2OPS
bin/dev
```

`bin/dev` monte l'application, PostgreSQL et les dependances, applique les migrations et lance une premiere collecte. Les tests :

```bash
bin/test
```

## Ce que fait la gazette

La gazette lit la presse francaise toute la journee, nettoie et regroupe les articles par theme, puis publie a 7 h une edition datee (HTML et JSON) qui dit les sujets du jour, les titres qui les traitent et les liens. Ce n'est pas un lecteur d'actualite, c'est un radar editorial. Aucune donnee personnelle : seulement des titres, des extraits courts et des liens publics.

## Architecture

```mermaid
flowchart LR
  COL["1. Collecte<br/>190 sources RSS, httpx<br/>toutes les 30 min"]
  BR["2. Stockage brut<br/>PostgreSQL, articles_bruts"]
  NET["3. Nettoyage et qualite<br/>14 regles R01-R14<br/>articles_propres, rejets"]
  THM["4. Themes<br/>fastembed MiniLM + HDBSCAN<br/>nommage c-TF-IDF"]
  REG["Registre et evaluation<br/>table runs, versions_modele<br/>seuils, derive, retour arriere"]
  ED["5. Edition de 7 h<br/>HTML + JSON dates<br/>nginx, lecture seule"]
  SUP["6. Supervision<br/>Grafana, Prometheus<br/>alertes, sauvegarde"]

  COL -->|articles bruts| BR
  BR -->|du jour| NET
  NET -->|articles propres| THM
  THM -->|metriques et artefacts| REG
  REG -->|version retenue| ED
  THM -->|themes et volumes| ED
  NET -.->|rapport qualite| SUP
  THM -.->|metriques regroupement| SUP
  ED -.->|statut publication| SUP
  SUP -.->|alerte| COL

  classDef input fill:#2563eb,stroke:#1e3a8a,color:#fff
  classDef store fill:#D4A437,stroke:#7a5e18,color:#111
  classDef process fill:#7c3aed,stroke:#4c1d95,color:#fff
  classDef ok fill:#16a34a,stroke:#14532d,color:#fff
  classDef sup fill:#001329,stroke:#000,color:#fff
  class COL input
  class BR,REG store
  class NET,THM process
  class ED ok
  class SUP sup
```

Le detail, boite par boite, dans [`docs/architecture.md`](docs/architecture.md).

## Le pipeline du matin (heure de Paris)

| Tache | Quand | Ce qu'elle fait |
|---|---|---|
| `collector` | toutes les 30 min | lit les sources, ecrit dans `articles_bruts`, tient l'etat des sources |
| `clean` | 15 et 45 de chaque heure | nettoie, controle, produit le rapport de qualite du jour |
| `themes` | 6 h 50 | regroupe les articles propres du jour, trace le run |
| `edition` | 6 h 50 | publie l'edition HTML et JSON, en lecture seule |
| `purge` | 7 h 30 | retire les articles bruts de plus de 7 jours |

## Les dix TD

| TD | Livrable | Version |
|---|---|---|
| 1 Cadrage | perimetre, schema cible, `sources.csv` | 0.1.0 |
| 2 Socle | CI verte qui publie une image, lancement en deux commandes | 0.1.0 |
| 3 Collecter | collecte planifiee, table des sources avec mise en sommeil | 0.3.0 |
| 4 Nettoyer | 14 regles testees, `articles_propres`, rapport de qualite | 0.4.0 |
| 5 MLOps 1 | regroupement reproductible (fastembed + HDBSCAN), runs traces | 0.5.0 |
| 6 MLOps 2 | evaluation a seuils, registre, retour arriere, fiche modele | 0.6.0 |
| 7 Edition | edition de 7 h publiee seule, controles, archive, journal | 0.7.0 |
| 8 Surveiller | tableau de bord, 3 alertes prouvees, runbook, sauvegarde restauree | 0.8.0 |
| 9 IaC | tout en code (Terraform k3s), reconstruction chronometree | 0.9.0 |
| 10 Rapport | rapport technique, table des 17 criteres en annexe | 1.0.0 |

## Integration et livraison continues

Un push declenche [`.github/workflows/ci.yml`](.github/workflows/ci.yml) :

```
lint (ruff + flake8) -> tests (pytest, vrai PostgreSQL) -> eval du modele (TD 6)
   -> secrets (gitleaks) -> build de l'image -> scan (trivy) -> push ghcr.io
```

Une CI rouge bloque le merge. Les images portent le tag `YYYYMMDDHHMMSS-sha`, le nom de branche et `latest` sur `main`. Une pull request construit et scanne l'image mais ne la publie pas (le code n'est pas encore relu). Strategie detaillee : [`docs/ci-cd.md`](docs/ci-cd.md).

## Stack technique

| Couche | Choix |
|---|---|
| Langage | Python 3.12 |
| Base | PostgreSQL 16, migrations versionnees (`migrations/NNN_*.sql`) |
| Collecte | `httpx`, un connecteur RSS par titre, 190 sources, 101 departements |
| Themes | `fastembed` (MiniLM multilingue, ONNX sur CPU), HDBSCAN, nommage c-TF-IDF |
| Edition | `nginx` non root, NodePort, HTML et JSON dates |
| Conteneurs | Docker multi-etapes, image finale petite, utilisateur non root |
| Orchestration | k3s (Kubernetes), CronJobs |
| Infra as code | Terraform (namespace, deploiements, CronJobs, secrets, volumes) |
| Supervision | Prometheus, node-exporter, Grafana (tableau de bord provisionne, alertes) |
| CI/CD | GitHub Actions, registre ghcr.io, gitleaks, trivy |

## Structure du depot

```
src/          le code applicatif (collecte, nettoyage, themes, edition, registre, supervision)
tests/        les tests unitaires et les tests contre un vrai PostgreSQL
migrations/   le schema en migrations versionnees
config/       sources.csv, seuils (clustering, evaluation, edition), stopwords
scripts/      generation du tableau de bord, sauvegarde, rendu du rapport
terraform/    l'infrastructure en code (k3s), portee par Emilien
bin/          bin/dev, bin/test, bin/tf
docs/         la documentation (voir ci-dessous)
```

## Documentation

| Fichier | Sujet |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | le schema d'ensemble et ce qui circule |
| [`docs/cadrage.md`](docs/cadrage.md) | la note de cadrage du TD 1 et ses revisions |
| [`docs/ci-cd.md`](docs/ci-cd.md) | la strategie d'integration continue, le delai commit vers edition |
| [`docs/ci-github.md`](docs/ci-github.md) | la CI expliquee bloc par bloc |
| [`docs/tables-sources-passages.md`](docs/tables-sources-passages.md) | l'etat des sources et l'historique des passages |
| [`docs/donnees.md`](docs/donnees.md) | le contrat de donnees, le dictionnaire des champs, la tracabilite |
| [`docs/qualite.md`](docs/qualite.md) | les regles d'exclusion et le rapport de qualite |
| [`docs/mlops.md`](docs/mlops.md) | le regroupement, les runs, le registre, la derive |
| [`docs/fiche-modele.md`](docs/fiche-modele.md) | la fiche du modele de regroupement |
| [`docs/exploitation.md`](docs/exploitation.md) | le tableau de bord, les alertes, les metriques |
| [`docs/runbook.md`](docs/runbook.md) | la conduite a tenir en cas d'incident |
| [`docs/deploiement.md`](docs/deploiement.md) | le deploiement sur le cluster |
| [`docs/terraform-syntaxe.md`](docs/terraform-syntaxe.md) | la syntaxe Terraform utilisee, pour qui decouvre HCL |
| [`docs/infra.md`](docs/infra.md) | l'infrastructure en code, la reconstruction, le cout |
| [`docs/securite.md`](docs/securite.md) | l'inventaire des secrets et le chiffrement verifie |
| [`docs/journal.md`](docs/journal.md) | le journal de bord des intersessions |
| [`docs/rapport.pdf`](docs/rapport.pdf) | le rapport technique et la table des 17 criteres |
| [`docs/rapports/`](docs/rapports/README.md) | un rapport par TD, en PDF et en Markdown, pour expliquer l'existant |
| [`docs/pipeline.md`](docs/pipeline.md) | instantane de la V1 au 23/11 (historique) |

## Securite

Aucun secret dans le depot ni dans une image : tout est injecte par l'environnement (`.env` ignore par git, puis Secrets Kubernetes). La CI cherche les secrets commites (`gitleaks`) et scanne l'image (`trivy`). Les 212 sources sont collectees en HTTPS. L'edition se lit en HTTPS sur `https://servemilien.tail1431b2.ts.net:8443/` (reseau Tailscale). Detail et rotation : [`docs/securite.md`](docs/securite.md).

## Tests

107 tests, dont des tests contre un vrai PostgreSQL (service de la CI) : migrations, zero doublon, etat des sources. En local, `bin/test` lance la suite contre une base jetable.

## Equipe et licence

Binome Adam Beloucif et Emilien Morice, groupe M2-DE2, intervenant Paul Gabriel (SRE, Data for Good). Conventions de contribution : [`CONTRIBUTING.md`](CONTRIBUTING.md). Journal des versions : [`CHANGELOG.md`](CHANGELOG.md). Licence : [`LICENSE`](LICENSE).
