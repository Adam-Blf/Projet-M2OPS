# Les tables `sources` et `passages` (TD 3)

Fiche d'apprentissage du projet M2Ops. Elle explique ce que la collecte et la
purge écrivent désormais dans PostgreSQL, et montre le code ajouté ou modifié.

Fichiers touchés : `src/storage.py`, `src/collect.py`, `src/purge.py`,
`tests/test_collect.py`, `tests/test_storage.py` (nouveau),
`.github/workflows/ci.yml`.

---

## 0. Pourquoi ces tables

Le TD 3 demande que « la table des sources dise l'état de chacune ».

Avant ce changement, l'état des sources n'existait que dans des fichiers texte
(`data/logs/fetch_log.jsonl` et `runs.jsonl`), et **Grafana ne lit que la
base**. On ajoute donc deux tables :

| Table | Une ligne par… | Comportement | Répond à… |
|---|---|---|---|
| `sources` | source | **réécrite** à chaque collecte | « là, maintenant, quelles sources vont bien ? » |
| `passages` | exécution (collecte ou purge) | **ajoutée**, jamais réécrite | « est-ce que ça a tourné tous les matins ? » |

Les logs, c'est le journal de bord ; la table `sources`, c'est le tableau de
bord.

### Exemple de `sources` (valeurs réelles du 23/11)

| source | état | HTTP | dans le flux | nouveaux | dernier article |
|---|---|---|---|---|---|
| Le Monde | ok | 200 | 16 | 16 | 23/11 06:00 |
| La Croix | ok | 200 | 50 | 28 | 23/11 06:48 |
| Midi Libre | ok | 200 | 100 | 67 | 23/11 06:31 |
| Le Dauphiné Libéré | ok | 200 | 20 | 20 | 23/11 06:50 |
| France 3 Bretagne | ok | 200 | 30 | 9 | **22/11 18:25** |

### Exemple de `passages`

| début | tâche | état | sources ok | erreurs | ajoutés | durée |
|---|---|---|---|---|---|---|
| 22/11 07:00 | collecte | ok | 5 | 0 | 129 | 3,0 s |
| 22/11 07:30 | purge | ok | – | – | 276 supprimés | 0,5 s |
| 23/11 07:00 | collecte | ok | 5 | 0 | 140 | 2,7 s |

---

## 1. `src/storage.py` : la base de données

C'est le seul fichier qui parle à PostgreSQL ; les autres l'appellent.

### 1a. Créer les tables

Le texte `SCHEMA` est exécuté au début de chaque collecte et de chaque purge
(fonction `ensure_schema`).

```sql
CREATE TABLE IF NOT EXISTS sources (
    source_id          TEXT        PRIMARY KEY,
    nom                TEXT        NOT NULL,
    type               TEXT,
    region             TEXT,
    url                TEXT,
    dernier_passage    TIMESTAMPTZ NOT NULL,
    dernier_run_id     TEXT        NOT NULL,
    statut             TEXT        NOT NULL,  -- ok, not_modified, error, skipped_robots
    http_status        INTEGER,
    duree_ms           INTEGER,
    articles_flux      INTEGER,               -- articles presents dans le flux
    articles_ajoutes   INTEGER,               -- articles nouveaux en base
    erreur             TEXT,
    dernier_succes     TIMESTAMPTZ,           -- dernier passage ok ou not_modified
    dernier_article_le TIMESTAMPTZ,           -- date de publication la plus recente vue
    echecs_consecutifs INTEGER     NOT NULL DEFAULT 0
);
```

| Mot | Sens |
|---|---|
| `CREATE TABLE IF NOT EXISTS` | ne crée la table **que si elle n'existe pas** : on peut relancer sans risque, et en production elle apparaît toute seule à la prochaine collecte |
| `TEXT`, `INTEGER` | texte, nombre entier |
| `TIMESTAMPTZ` | date et heure avec fuseau |
| `PRIMARY KEY` | identifiant unique : **impossible d'avoir deux lignes pour la même source** |
| `NOT NULL` | la colonne doit toujours être remplie |
| `DEFAULT 0` | la valeur quand on n'en donne pas |

```sql
CREATE TABLE IF NOT EXISTS passages (
    id                 BIGSERIAL   PRIMARY KEY,
    run_id             TEXT        NOT NULL,
    tache              TEXT        NOT NULL CHECK (tache IN ('collecte', 'purge')),
    debut              TIMESTAMPTZ NOT NULL,
    fin                TIMESTAMPTZ,
    statut             TEXT        NOT NULL,  -- en_cours, ok, partiel, echec
    sources_total      INTEGER,
    sources_ok         INTEGER,
    sources_erreur     INTEGER,
    articles_ajoutes   INTEGER,
    articles_supprimes INTEGER,
    duree_s            REAL,
    details            JSONB,
    erreur             TEXT
);
CREATE INDEX IF NOT EXISTS passages_tache_debut ON passages (tache, debut);
```

| Mot | Sens |
|---|---|
| `BIGSERIAL` | numéro qui s'incrémente tout seul (1, 2, 3…) |
| `CHECK (tache IN (...))` | la base **refuse** toute autre valeur que `collecte` ou `purge` |
| `fin` sans `NOT NULL` | reste vide tant que le passage n'est pas terminé |
| `REAL` | nombre à virgule (durée en secondes) |
| `JSONB` | petit bloc JSON libre pour les détails propres à chaque tâche |
| `CREATE INDEX` | sommaire qui accélère « les derniers passages de collecte » (Grafana, alertes) |

Une constante Python, utilisée à plusieurs endroits :

```python
# Statuts d'une source qui comptent comme un succes (le flux a repondu normalement).
SOURCE_SUCCES = ("ok", "not_modified")
```

`not_modified` est la réponse **304** (« rien de nouveau depuis hier ») : le flux
a répondu, c'est un **succès**.

### 1b. `upsert_source` : écrire l'état d'une source

« Upsert » = **up**date + in**sert** : on crée la ligne si elle n'existe pas,
sinon on la met à jour.

```python
def upsert_source(conn, source: dict, entry: dict, dernier_article_le: str | None) -> None:
    succes = entry["status"] in SOURCE_SUCCES
    with conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO sources AS s (source_id, nom, ..., echecs_consecutifs)
            VALUES (%(sid)s, %(nom)s, ...,
                CASE WHEN %(succes)s THEN %(ts)s::timestamptz END,   -- dernier_succes
                %(dernier_article)s,
                CASE WHEN %(succes)s THEN 0 ELSE 1 END)              -- echecs_consecutifs
            ON CONFLICT (source_id) DO UPDATE SET
                statut = EXCLUDED.statut,
                http_status = EXCLUDED.http_status,
                ...
                dernier_succes = GREATEST(s.dernier_succes, EXCLUDED.dernier_succes),
                dernier_article_le = GREATEST(s.dernier_article_le, EXCLUDED.dernier_article_le),
                echecs_consecutifs = CASE WHEN %(succes)s THEN 0
                                          ELSE s.echecs_consecutifs + 1 END
            """,
            {"sid": entry["source_id"], "nom": ..., "succes": succes, ...},
        )
```

- **`entry`** est le bilan que la collecte produit déjà pour chaque source (celui
  des logs : `status`, `http_status`, `items`, `inserted`…). On le réutilise
  tel quel.
- **`%(sid)s`** : emplacement rempli par psycopg2 avec la valeur du
  dictionnaire. On n'écrit **jamais** les valeurs dans le texte SQL : c'est ce
  qui protège des injections SQL.
- **`INSERT … ON CONFLICT (source_id) DO UPDATE`** : « insère, et si la source
  existe déjà, mets-la à jour ». Une seule requête.
- **`EXCLUDED.xxx`** = la nouvelle valeur ; **`s.xxx`** = l'ancienne, déjà en
  base (`s` est l'alias donné par `AS s`).
- **`GREATEST(ancienne, nouvelle)`** garde la plus récente et **ignore les
  valeurs vides**. Si la source est en panne aujourd'hui, `dernier_succes`
  garde la valeur d'hier : on sait **depuis quand** elle ne marche plus.
- **`echecs_consecutifs`** : remis à 0 en cas de succès, sinon +1. Trois pannes
  de suite donnent 3.
- **`with conn`** : validé (commit) si tout va bien, annulé (rollback) en cas
  d'erreur. Jamais de demi-écriture.

### 1c. `start_passage` et `finish_passage` : tracer une exécution

```python
def start_passage(conn, run_id: str, tache: str, debut, sources_total: int | None = None) -> int:
    """Ouvre un passage (statut en_cours) et retourne son id."""
    with conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO passages (run_id, tache, debut, statut, sources_total)
            VALUES (%s, %s, %s, 'en_cours', %s)
            RETURNING id
            """,
            (run_id, tache, debut, sources_total),
        )
        return cur.fetchone()[0]
```

La ligne est créée **au début**, en `en_cours`. `RETURNING id` renvoie le
numéro donné par la base, pour retrouver la ligne à la fin.

```python
def finish_passage(conn, passage_id: int, statut: str, fin, duree_s: float, **valeurs) -> None:
    details = valeurs.get("details")
    with conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE passages SET statut = %s, fin = %s, duree_s = %s,
                sources_ok = %s, sources_erreur = %s, articles_ajoutes = %s,
                articles_supprimes = %s, details = %s, erreur = %s
            WHERE id = %s
            """,
            (statut, fin, duree_s, valeurs.get("sources_ok"), ..., passage_id),
        )
```

À la fin, on complète la même ligne (`WHERE id = …`). `**valeurs` permet de ne
passer que ce qui a du sens : la collecte donne `sources_ok`, la purge
`articles_supprimes`.

**Pourquoi en deux temps ?** Si la ligne n'était écrite qu'à la fin, un
passage tué en route (limite de 10 min, serveur éteint) ne laisserait **aucune
trace**. Ici, il reste `en_cours` sans `fin` : ça se voit.

---

## 2. `src/collect.py` : la collecte

### 2a. Retenir la date du dernier article du flux

```python
    dernier_article = None  # date de publication la plus recente vue dans le flux
    try:
        ...
        entry["items_valides"] = sum(1 for a in articles if a["date"])
        # dates ISO 8601 UTC de meme format : l'ordre alphabetique est l'ordre chronologique
        dernier_article = max((a["date"] for a in articles if a["date"]), default=None)
```

- On prend la date de chaque article qui en a une, puis la plus grande
  (`max`), donc la plus récente.
- Les dates sont du texte au format `2026-11-23T05:48:14+00:00` : comparer les
  textes revient à comparer les dates.
- `default=None` : pas de plantage si aucun article n'est daté.

C'est cette valeur qui révèle une source « muette » (le flux répond, mais rien
de neuf n'y est publié), comme France 3 Bretagne.

### 2b. Écrire l'état de la source, quoi qu'il arrive

```python
    finally:
        entry["duration_ms"] = round((time.monotonic() - t0) * 1000)
        if ctx.conn is not None:
            try:
                storage.upsert_source(ctx.conn, source, entry, dernier_article)
            except Exception as exc:  # l'etat de la source ne doit pas faire tomber le run
                entry["db_error"] = f"{type(exc).__name__}: {exc}"
                try:
                    ctx.conn.rollback()
                except Exception:
                    pass
        try:
            append_jsonl(ctx.log_file, entry)   # (existait deja)
```

- **Dans le `finally`** : ce bloc s'exécute **toujours** (succès, 304,
  robots.txt, plantage). Une source en panne met donc **aussi** sa ligne à
  jour, et c'est là que c'est le plus utile.
- **`if ctx.conn is not None`** : en `--dry-run`, pas de connexion, rien en
  base.
- **Le `try/except`** : si l'écriture échoue, on le note (`db_error`) et on
  passe à la source suivante. Règle du projet : **une source ne fait jamais
  tomber les autres**.
- **`rollback()`** remet la connexion en état propre ; sinon PostgreSQL
  refuserait les requêtes suivantes.

### 2c. Le statut d'un passage

```python
def statut_passage(results: list[dict]) -> tuple[str, int, int]:
    nb_ok = sum(1 for r in results if r["status"] in storage.SOURCE_SUCCES)
    nb_erreur = len(results) - nb_ok
    if nb_erreur == 0:
        return "ok", nb_ok, nb_erreur
    if nb_ok == 0:
        return "echec", nb_ok, nb_erreur
    return "partiel", nb_ok, nb_erreur
```

Fonction **pure** (ni réseau ni base) : elle compte, donc elle se teste
facilement.

| Résultat des 5 sources | Statut |
|---|---|
| 5 ok | `ok` |
| 3 ok, 2 en erreur | `partiel` |
| 0 ok | `echec` |

Une source bloquée par robots.txt compte comme un échec : la gazette n'a pas
ses articles.

### 2d. Ouvrir puis fermer le passage dans `main()`

À l'ouverture :

```python
    passage_id = None
    if not args.dry_run:
        try:
            conn = storage.connect()
            storage.ensure_schema(conn)          # cree les tables si besoin
            passage_id = storage.start_passage(conn, run_id, "collecte", now_utc(), len(sources))
```

À la fermeture, après toutes les sources :

```python
    if conn is not None:
        statut, nb_ok, nb_erreur = statut_passage(results)
        try:
            storage.finish_passage(
                conn, passage_id, statut, now_utc(), summary["duration_s"],
                sources_ok=nb_ok,
                sources_erreur=nb_erreur,
                articles_ajoutes=summary["articles_inseres"],
                details={"statuts": counts},       # ex. {"ok": 4, "not_modified": 1}
            )
        except Exception as exc:
            log("run_error", run_id=run_id, error=f"passage non enregistre : {exc}".strip())
        conn.close()
```

Le `conn.close()` a été **déplacé** : la connexion reste ouverte jusqu'à la
fermeture du passage.

Seul cas sans passage enregistré : **la base est injoignable** (on ne peut pas
écrire dans une base qui ne répond pas). Ce cas sera couvert par l'alerte
« pas de passage réussi depuis 26 h ».

---

## 3. `src/purge.py` : la purge

### 3a. Une fonction pour tout fermer proprement

La purge peut s'arrêter à trois endroits (erreur base, erreur fichiers, fin
normale). Une seule fonction évite de répéter le code :

```python
def _fermer(conn, passage_id, statut: str, t0: float, **valeurs) -> None:
    """Ferme le passage (s'il a ete ouvert) puis la connexion, sans jamais lever."""
    if conn is None:
        return
    try:
        if passage_id is not None:
            try:
                conn.rollback()  # au cas ou une requete precedente a echoue
            except Exception:
                pass
            storage.finish_passage(
                conn, passage_id, statut, now_utc(), round(time.monotonic() - t0, 1), **valeurs
            )
    except Exception as exc:
        log("purge_error", error=f"passage non enregistre : {exc}".strip())
    finally:
        try:
            conn.close()
        except Exception:
            pass
```

- Le `_` initial est une convention Python pour « fonction interne au
  fichier ».
- **« Sans jamais lever »** : quoi qu'il arrive ici, la purge ne plante pas, le
  problème est seulement noté dans le log.
- Le `finally` garantit que la connexion est **toujours** fermée.

### 3b. Les trois sorties

```python
            if not args.dry_run:
                passage_id = storage.start_passage(conn, run_id, "purge", now)
            articles = storage.purge_articles(conn, args.days, dry_run=args.dry_run)
        except Exception as exc:
            log("purge_error", error=f"base : {exc}".strip())
            _fermer(conn, passage_id, "echec", t0, erreur=f"base : {exc}".strip())   # sortie 1
            return 1
    ...
    except OSError as exc:
        log("purge_error", error=str(exc))
        _fermer(conn, passage_id, "echec", t0, articles_supprimes=articles, erreur=str(exc))  # sortie 2
        return 1

    _fermer(conn, passage_id, "ok", t0,                                                  # sortie 3
        articles_supprimes=articles,
        details={"jours": args.days, "dossiers_bruts": raw_days, "lignes_journal": log_lines},
    )
```

- **`if not args.dry_run`** : un essai à blanc ne laisse aucune trace.
- En cas d'échec, la ligne garde l'**erreur** : on sait ce qui a cassé sans
  lire les logs.
- **`details`** garde ce qui a été fait sur les fichiers (ex.
  `{"jours": 7, "dossiers_bruts": ["2026-11-15"], …}`).

Les tables `sources` et `passages` ne sont **pas** purgées : elles sont
minuscules (5 lignes, 2 lignes par jour) et servent à prouver la régularité.

---

## 4. Les tests

### 4a. Sans base (`tests/test_collect.py`)

```python
def test_statut_passage():
    ok = {"status": "ok"}
    inchange = {"status": "not_modified"}
    erreur = {"status": "error"}
    robots = {"status": "skipped_robots"}
    assert collect.statut_passage([ok, inchange]) == ("ok", 2, 0)
    assert collect.statut_passage([ok, erreur]) == ("partiel", 1, 1)
    assert collect.statut_passage([erreur, robots]) == ("echec", 0, 2)
    assert collect.statut_passage([]) == ("ok", 0, 0)
```

`assert` = « vérifie que c'est vrai, sinon le test échoue ».

### 4b. Sur une vraie base (`tests/test_storage.py`)

Pour tester du SQL, il faut un vrai PostgreSQL.

```python
DSN = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL non defini")
```

Sans base de test, ces tests sont **sautés** (pas en échec). C'est aussi une
sécurité : ils effacent les tables, il ne faut jamais les lancer sur la
production.

```python
@pytest.fixture
def conn():
    c = psycopg2.connect(DSN)
    with c, c.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS articles_bruts, sources, passages")
    storage.ensure_schema(c)
    yield c
    c.close()
```

Une **fixture** est une préparation commune : avant chaque test, les tables
sont effacées puis recréées vides. Chaque test part d'une base propre.

Le test le plus parlant :

```python
def test_echecs_consecutifs_puis_retour_a_la_normale(conn, tmp_path):
    passer(conn, tmp_path, flux_ok, "run-1")              # 1. la source marche
    succes = ligne_source(conn)["dernier_succes"]

    passer(conn, tmp_path, flux_en_panne, "run-2")        # 2. panne (HTTP 500)
    passer(conn, tmp_path, flux_en_panne, "run-3")        # 3. encore en panne
    s = ligne_source(conn)
    assert s["statut"] == "error" and s["erreur"] == "HTTP 500"
    assert s["echecs_consecutifs"] == 2
    assert s["dernier_succes"] == succes  # le dernier succes n'est pas efface

    ...
    passer(conn, tmp_path, flux_ok, "run-4")              # 4. elle remarche
    s = ligne_source(conn)
    assert s["statut"] == "ok" and s["echecs_consecutifs"] == 0 and s["erreur"] is None
```

`flux_ok` et `flux_en_panne` sont de **faux serveurs** (`httpx.MockTransport`) :
pas d'Internet, le test choisit ce que « répond » le site.

| Test | Ce qu'il prouve |
|---|---|
| `test_source_ok_cree_sa_ligne` | une première collecte crée la ligne avec les bonnes valeurs |
| `test_source_304_reste_un_succes` | « rien de neuf » n'est pas une erreur |
| `test_echecs_consecutifs_puis_retour_a_la_normale` | le compteur monte, le dernier succès est gardé, tout se remet à zéro |
| `test_une_seule_ligne_par_source` | 3 collectes = 1 seule ligne |
| `test_passage_ouvert_puis_ferme` | `en_cours` puis fermé avec les bons chiffres |
| `test_purge_trace_son_passage` | une vraie purge laisse sa ligne |
| `test_purge_dry_run_ne_trace_rien` | un essai à blanc ne laisse rien |

Résultat : **21 tests sur 21**, lint ok. Un essai réel (Le Monde + La Croix,
puis une purge) sur une base jetable a donné les lignes attendues.

---

## 5. La CI (`.github/workflows/ci.yml`)

Pour que ces tests tournent aussi sur GitHub, on lui fournit une base :

```yaml
    services:
      postgres:
        image: postgres:16-alpine
        env:
          POSTGRES_DB: m2ops_test
          POSTGRES_USER: m2ops
          POSTGRES_PASSWORD: m2ops
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U m2ops -d m2ops_test"
          --health-interval 5s --health-timeout 3s --health-retries 10
```

- **`services`** : GitHub démarre un PostgreSQL **à côté** de la machine de
  CI, le temps du passage, puis le détruit.
- **`--health-cmd`** : on attend que la base réponde avant de continuer.
- Le mot de passe en clair n'est **pas un secret** : base jetable, vide, isolée,
  qui ne vit que quelques secondes.

```yaml
      - name: Tests
        env:
          TEST_DATABASE_URL: postgresql://m2ops:m2ops@localhost:5432/m2ops_test
        run: python -m pytest tests/ -v
```

---

## 6. Ce qui n'a pas changé

- La table `articles_bruts` et l'insertion des articles.
- Les fichiers de log `fetch_log.jsonl` et `runs.jsonl`.
- Le comportement en cas de panne et les codes de sortie.
