# La CI GitHub du projet : comment ça marche

Fiche d'apprentissage du projet M2Ops, qui explique le fichier
`.github/workflows/ci.yml`.

---

## 1. Le principe

**GitHub Actions** est le service d'automatisation intégré à GitHub. On lui
donne une recette, le fichier `ci.yml`. À chaque événement choisi (un push, par
exemple), GitHub **prête une machine**, y exécute la recette, puis **la
détruit**.

Le serveur du projet n'intervient à aucun moment : tout se passe chez GitHub.

---

## 2. Ce qui se passe après un `git push`

```
 toi              GitHub                     machine prêtée (runner)         ghcr.io
  │                 │                                │                          │
  │── git push ────►│                                │                          │
  │                 │ lit .github/workflows/ci.yml   │                          │
  │                 │ « push sur main ? oui »        │                          │
  │                 │── démarre une VM Ubuntu ──────►│                          │
  │                 │   + un PostgreSQL jetable      │                          │
  │                 │                                │ 1. récupère le code      │
  │                 │                                │ 2. installe Python 3.12  │
  │                 │                                │ 3. installe les dépend.  │
  │                 │                                │ 4. lint                  │
  │                 │                                │ 5. tests (avec la base)  │
  │                 │                                │ 6. évalue le modèle      │
  │                 │                                │ 7. gitleaks (secrets)    │
  │                 │                                │ 8. docker build          │
  │                 │                                │ 9. trivy (failles)       │
  │                 │                                │ 10. docker push ────────►│ image rangée
  │                 │◄── résultat (vert / rouge) ────│                          │
  │                 │     la VM est détruite         ✕                          │
```

Si une étape échoue, les étapes suivantes sont annulées et le passage devient
**rouge**. On ne publie donc jamais d'image dont les tests échouent.

---

## 3. Les briques utilisées

| Brique | Rôle | Dans le fichier |
|---|---|---|
| **Workflow** | La recette, écrite dans un fichier YAML | `.github/workflows/ci.yml` |
| **Événement** | Ce qui déclenche le workflow | `on: push / pull_request / workflow_dispatch` |
| **Runner** | La machine prêtée par GitHub : une VM Ubuntu neuve à chaque passage, avec Docker, git et Python. Gratuite pour un dépôt public | `runs-on: ubuntu-latest` |
| **Job** | Un groupe d'étapes exécutées sur la même machine. Le projet n'en a qu'un | `build-and-test:` |
| **Step** | Une étape. Si elle échoue, la suite est annulée | chaque `- name:` |
| **Action** | Une étape toute faite, écrite par d'autres et réutilisée | `uses: actions/checkout@v5` |
| **`run:`** | Des commandes shell écrites par nous | `run: pytest …` |
| **GITHUB_TOKEN** | Un mot de passe temporaire que GitHub crée pour le passage et détruit à la fin | `secrets.GITHUB_TOKEN` |
| **GHCR** | Le registre d'images de GitHub (GitHub Container Registry), l'équivalent de Docker Hub | `ghcr.io/adam-blf/projet-m2ops` |

---

## 4. Le fichier, bloc par bloc

### a. Quand le workflow se lance

```yaml
on:
  push:
    branches: [main, dev_emilien]   # un push sur l'une de ces branches
  pull_request:
    branches: [main]                # une PR qui vise main
  workflow_dispatch:                # le bouton « Run workflow » de l'onglet Actions
```

### b. Les droits du jeton

```yaml
permissions:
  contents: read      # lire le code
  packages: write     # écrire dans ghcr.io
```

On accorde le **minimum** : le jeton ne peut ni modifier le code ni toucher aux
réglages du dépôt.

### c. La machine

```yaml
jobs:
  build-and-test:
    runs-on: ubuntu-latest
```

### d. Étapes 1 à 3 : préparer la machine

```yaml
- uses: actions/checkout@v5          # copie la branche poussée dans la VM
- uses: actions/setup-python@v6      # installe Python
  with:
    python-version: "3.12"
    cache: pip                       # garde les paquets d'un passage à l'autre
- run: pip install -r requirements-dev.txt   # dépendances + pytest, ruff, flake8
```

Le `@v5` **fige la version** de l'action. Ainsi, une mise à jour faite par
d'autres ne peut pas casser la CI sans prévenir.

### e. Étapes 4 et 5 : vérifier le code

```yaml
- run: |
    ruff check .                              # style et erreurs courantes
    flake8 src/ tests/ --max-line-length=100  # second contrôle de style
- run: python -m pytest tests/ -v             # les tests unitaires
```

Si une commande se termine en erreur, l'étape devient rouge et tout s'arrête.

### e bis. Étapes 6 et 7 : évaluer le modèle, chercher des secrets

```yaml
- run: python -m src.eval_ci tests/fixtures/eval/vecteurs-hier.npz   # TD 6
- uses: gitleaks/gitleaks-action@v2                                   # TD 8
```

L'évaluation regroupe les vecteurs d'hier avec `config/clustering.yaml` du commit et
compare les métriques aux seuils de `config/evaluation.yaml` : une configuration qui
dégrade les thèmes rend la PR rouge. gitleaks relit tout l'historique (d'où
`fetch-depth: 0` au checkout) et bloque au premier secret commité.

Les tests tournent contre un vrai PostgreSQL, déclaré dans `services:` : une base
jetable démarrée à côté du job et détruite avec lui.

### f. Étape 8 : construire l'image

```bash
IMAGE="ghcr.io/${GITHUB_REPOSITORY,,}"   # Adam-Blf/Projet-M2OPS → adam-blf/projet-m2ops
SHA="${GITHUB_SHA::7}"                   # 7 premiers caractères du commit
DATE="$(date -u +%Y%m%d%H%M%S)"          # ex. 20261120094517
BRANCHE="${GITHUB_REF_NAME//\//-}"       # dev_emilien (un / deviendrait un -)
```

- GitHub **fournit automatiquement** les variables `GITHUB_…` à chaque passage.
- `,,` met le texte en minuscules, car ghcr.io refuse les majuscules.

```bash
docker build -t $IMAGE:$SHA -t $IMAGE:$DATE-$SHA -t $IMAGE:$BRANCHE \
  --label org.opencontainers.image.source=https://github.com/... .
```

- `docker build` lit le **`Dockerfile`** du projet, le même qu'en local. Il
  procède en deux étages : d'abord l'installation des dépendances, puis une
  image finale légère où le programme tourne sous un utilisateur non root
  (UID 1000).
- Chaque `-t` donne un nom à l'image : on obtient **trois noms pour la même
  image**.
- Le `--label source` rattache l'image au dépôt. C'est pour cela qu'elle
  apparaît dans « Packages » sur la page GitHub, et qu'elle a hérité de la
  visibilité **publique** du dépôt.

Pour un push sur `main`, on ajoute aussi le tag `:latest`.

### g. Étape 10 : publier (après le scan trivy, étape 9)

```yaml
- if: github.event_name != 'pull_request'     # pas pour une PR
  run: |
    echo "$GITHUB_TOKEN" | docker login ghcr.io -u <auteur du push> --password-stdin
    docker push --all-tags "$IMAGE"
```

La CI se connecte au registre avec le jeton temporaire, puis envoie l'image
sous ses trois tags. Pour une PR, elle s'arrête après le build : le code n'a
pas encore été relu, on ne le publie donc pas.

---

## 5. Les trois tags

| Tag | Exemple | Usage |
|---|---|---|
| commit | `:1e67b5a` | retrouver **exactement** le code d'une image, revenir en arrière |
| date + commit | `:20261120094517-1e67b5a` | trier les images dans le temps (format annoncé au TD 2) |
| branche | `:dev_emilien` | étiquette **mobile**, qui désigne toujours la dernière image de la branche |

L'étiquette mobile permettra plus tard à k3s de récupérer tout seul la
dernière version. C'est la partie déploiement (CD).

---

## 6. CI ou CD ?

- **CI (intégration continue)** : vérifier le code et produire une image à
  chaque push. **C'est ce que fait ce fichier.**
- **CD (déploiement continu)** : faire tourner automatiquement cette nouvelle
  image en production, ici dans k3s. **Ce n'est pas encore fait** : k3s
  utilise toujours l'image importée à la main.

---

## 7. Où regarder

- **Onglet Actions** du dépôt : la liste des passages. On clique sur un
  passage, puis sur une étape, pour lire ses logs ligne par ligne.
- **Packages** (colonne de droite de la page d'accueil du dépôt) : l'image et
  ses tags.
- **Premier passage vert** : commit `1e67b5a` sur `dev_emilien`, le
  20/11/2026, en environ une minute.

---

## Aide-mémoire

| Je vois… | Ça veut dire… |
|---|---|
| `on:` | quand le workflow se lance |
| `runs-on:` | sur quelle machine |
| `uses:` | une action toute faite (avec sa version `@vX`) |
| `run:` | nos propres commandes shell |
| `with:` | les paramètres d'une action |
| `if:` | condition pour exécuter une étape |
| `${{ … }}` | expression évaluée par GitHub (ex. `secrets.GITHUB_TOKEN`) |
| `$GITHUB_…` | variable fournie automatiquement à chaque passage |
| `permissions:` | ce que le jeton temporaire a le droit de faire |
