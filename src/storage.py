"""Acces PostgreSQL : schema, insertion des articles, purge."""

import json
import os
import time

import psycopg2
from psycopg2.extras import execute_values

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles_bruts (
    id            BIGSERIAL PRIMARY KEY,
    url_canonique TEXT        NOT NULL UNIQUE,
    lien          TEXT        NOT NULL,
    titre         TEXT        NOT NULL,
    extrait       TEXT        CHECK (char_length(extrait) <= 200),
    publie_le     TIMESTAMPTZ,
    rubrique      TEXT,
    titre_presse  TEXT,
    source_id     TEXT        NOT NULL,
    source        TEXT        NOT NULL,
    type          TEXT,
    region        TEXT,
    collecte_le   TIMESTAMPTZ NOT NULL DEFAULT now(),
    run_id        TEXT        NOT NULL
);
CREATE INDEX IF NOT EXISTS articles_bruts_collecte_le ON articles_bruts (collecte_le);
CREATE INDEX IF NOT EXISTS articles_bruts_source_id ON articles_bruts (source_id);

-- Etat actuel de chaque source : une ligne par source, reecrite a chaque collecte.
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

-- Historique des executions : une ligne par passage (collecte ou purge), jamais reecrite
-- une fois terminee. Un passage reste "en_cours" s'il a ete tue avant la fin.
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
"""

# Statuts d'une source qui comptent comme un succes (le flux a repondu normalement).
SOURCE_SUCCES = ("ok", "not_modified")


def connect(retries: int = 5, delay: float = 2.0):
    """Connexion avec quelques essais (la base peut demarrer en meme temps que nous)."""
    last = None
    for attempt in range(1, retries + 1):
        try:
            conn = psycopg2.connect(
                host=os.environ.get("POSTGRES_HOST", "localhost"),
                port=int(os.environ.get("POSTGRES_PORT", "5432")),
                dbname=os.environ.get("POSTGRES_DB", "m2ops"),
                user=os.environ.get("POSTGRES_USER", "m2ops_user"),
                password=os.environ.get("POSTGRES_PASSWORD", ""),
                connect_timeout=5,
                application_name="m2ops",
            )
            conn.autocommit = False
            return conn
        except psycopg2.OperationalError as exc:
            last = exc
            if attempt < retries:
                time.sleep(delay * attempt)
    raise last


def ensure_schema(conn) -> None:
    with conn, conn.cursor() as cur:
        cur.execute(SCHEMA)


def insert_articles(conn, source: dict, articles: list[dict], source_id: str, run_id: str) -> int:
    """Insere les articles ; les URL deja connues sont ignorees. Retourne le nombre ajoute."""
    if not articles:
        return 0
    rows = [
        (
            a["url_canonique"],
            a["lien"],
            a["titre"],
            a["extrait"],
            a["date"],
            a["rubrique"],
            a["titre_presse"],
            source_id,
            source.get("nom", ""),
            source.get("type"),
            source.get("region"),
            run_id,
        )
        for a in articles
    ]
    with conn, conn.cursor() as cur:
        inserted = execute_values(
            cur,
            """
            INSERT INTO articles_bruts (url_canonique, lien, titre, extrait, publie_le,
                rubrique, titre_presse, source_id, source, type, region, run_id)
            VALUES %s
            ON CONFLICT (url_canonique) DO NOTHING
            RETURNING id
            """,
            rows,
            fetch=True,
        )
    return len(inserted)


def purge_articles(conn, days: int, dry_run: bool = False) -> int:
    """Supprime (ou compte, en dry_run) les articles collectes il y a plus de `days` jours."""
    with conn, conn.cursor() as cur:
        if dry_run:
            cur.execute(
                "SELECT count(*) FROM articles_bruts "
                "WHERE collecte_le < now() - make_interval(days => %s)",
                (days,),
            )
            return cur.fetchone()[0]
        cur.execute(
            "DELETE FROM articles_bruts WHERE collecte_le < now() - make_interval(days => %s)",
            (days,),
        )
        return cur.rowcount


def upsert_source(conn, source: dict, entry: dict, dernier_article_le: str | None) -> None:
    """Ecrit l'etat d'une source apres son passage (cree la ligne si elle n'existe pas).

    `entry` est le bilan de collect.process_source. Les compteurs de succes se
    calculent ici, dans la requete, a partir de la ligne precedente.
    """
    succes = entry["status"] in SOURCE_SUCCES
    with conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO sources AS s (source_id, nom, type, region, url, dernier_passage,
                dernier_run_id, statut, http_status, duree_ms, articles_flux,
                articles_ajoutes, erreur, dernier_succes, dernier_article_le,
                echecs_consecutifs)
            VALUES (%(sid)s, %(nom)s, %(type)s, %(region)s, %(url)s, %(ts)s, %(run_id)s,
                %(statut)s, %(http)s, %(duree)s, %(flux)s, %(ajoutes)s, %(erreur)s,
                CASE WHEN %(succes)s THEN %(ts)s::timestamptz END, %(dernier_article)s,
                CASE WHEN %(succes)s THEN 0 ELSE 1 END)
            ON CONFLICT (source_id) DO UPDATE SET
                nom = EXCLUDED.nom,
                type = EXCLUDED.type,
                region = EXCLUDED.region,
                url = EXCLUDED.url,
                dernier_passage = EXCLUDED.dernier_passage,
                dernier_run_id = EXCLUDED.dernier_run_id,
                statut = EXCLUDED.statut,
                http_status = EXCLUDED.http_status,
                duree_ms = EXCLUDED.duree_ms,
                articles_flux = EXCLUDED.articles_flux,
                articles_ajoutes = EXCLUDED.articles_ajoutes,
                erreur = EXCLUDED.erreur,
                -- GREATEST ignore les NULL : on garde la valeur precedente si rien de neuf
                dernier_succes = GREATEST(s.dernier_succes, EXCLUDED.dernier_succes),
                dernier_article_le = GREATEST(s.dernier_article_le, EXCLUDED.dernier_article_le),
                echecs_consecutifs = CASE WHEN %(succes)s THEN 0
                                          ELSE s.echecs_consecutifs + 1 END
            """,
            {
                "sid": entry["source_id"],
                "nom": source.get("nom") or entry["source_id"],
                "type": source.get("type"),
                "region": source.get("region"),
                "url": entry.get("url"),
                "ts": entry["ts"],
                "run_id": entry["run_id"],
                "statut": entry["status"],
                "http": entry.get("http_status"),
                "duree": entry.get("duration_ms"),
                "flux": entry.get("items"),
                "ajoutes": entry.get("inserted"),
                "erreur": entry.get("error"),
                "succes": succes,
                "dernier_article": dernier_article_le,
            },
        )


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


def finish_passage(conn, passage_id: int, statut: str, fin, duree_s: float, **valeurs) -> None:
    """Ferme un passage. `valeurs` : sources_ok, sources_erreur, articles_ajoutes,
    articles_supprimes, details (dict), erreur."""
    details = valeurs.get("details")
    with conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE passages SET statut = %s, fin = %s, duree_s = %s,
                sources_ok = %s, sources_erreur = %s, articles_ajoutes = %s,
                articles_supprimes = %s, details = %s, erreur = %s
            WHERE id = %s
            """,
            (
                statut,
                fin,
                duree_s,
                valeurs.get("sources_ok"),
                valeurs.get("sources_erreur"),
                valeurs.get("articles_ajoutes"),
                valeurs.get("articles_supprimes"),
                json.dumps(details, ensure_ascii=False) if details is not None else None,
                valeurs.get("erreur"),
                passage_id,
            ),
        )
