"""Acces PostgreSQL : connexion, migrations, insertion des articles, purge.

Le schema vit dans migrations/NNN_*.sql (voir src/migrate.py)."""

import json
import os
import time

import psycopg2
from psycopg2.extras import execute_values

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


def ensure_schema(conn) -> list[str]:
    """Applique les migrations versionnees qui manquent (dossier migrations/)."""
    from src.migrate import apply_all

    return apply_all(conn)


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
        deleted = cur.rowcount
        cur.execute("DELETE FROM collectes WHERE quand < now() - make_interval(days => %s)",
                    (days,))
        return deleted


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
