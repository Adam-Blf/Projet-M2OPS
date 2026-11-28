"""Migrations SQL versionnees (dossier migrations/, fichiers NNN_nom.sql).

Chaque fichier est applique une seule fois, dans l'ordre de son numero, et note dans
`schema_migrations`. Un verrou consultatif PostgreSQL evite que deux taches lancees en
meme temps (collecte et purge) appliquent la meme migration.

    python -m src.migrate            # applique ce qui manque
    python -m src.migrate --status   # liste appliquees / en attente
"""

import argparse
import re
import sys
from pathlib import Path

from src.reader import PROJECT_ROOT

MIGRATIONS_DIR = PROJECT_ROOT / "migrations"
_NAME = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")
_LOCK_ID = 727_2026  # identifiant arbitraire du verrou consultatif


def available(directory: Path = MIGRATIONS_DIR) -> list[tuple[str, Path]]:
    """(version, chemin) tries par version ; refuse les numeros en double."""
    found = sorted((m.group(1), p) for p in directory.glob("*.sql") if (m := _NAME.match(p.name)))
    versions = [v for v, _ in found]
    if len(versions) != len(set(versions)):
        raise ValueError(f"numeros de migration en double dans {directory}")
    return found


def applied(conn) -> set[str]:
    with conn.cursor() as cur:
        cur.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " version TEXT PRIMARY KEY, nom TEXT NOT NULL,"
            " appliquee_le TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        cur.execute("SELECT version FROM schema_migrations")
        return {r[0] for r in cur.fetchall()}


def apply_all(conn, directory: Path = MIGRATIONS_DIR) -> list[str]:
    """Applique les migrations manquantes, chacune dans sa transaction. Retourne les noms."""
    done = []
    with conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_ID,))
        already = applied(conn)
        for version, path in available(directory):
            if version in already:
                continue
            with conn.cursor() as cur:
                cur.execute(path.read_text(encoding="utf-8"))
                cur.execute(
                    "INSERT INTO schema_migrations (version, nom) VALUES (%s, %s)",
                    (version, path.name),
                )
            done.append(path.name)
    return done


def main(argv=None) -> int:
    from src import storage
    from src.utils import log

    p = argparse.ArgumentParser(description="Migrations SQL versionnees")
    p.add_argument("--status", action="store_true")
    args = p.parse_args(argv)
    conn = storage.connect()
    try:
        if args.status:
            done = applied(conn)
            conn.commit()
            for version, path in available():
                print(("appliquee " if version in done else "en attente ") + path.name)
            return 0
        log("migrations", appliquees=apply_all(conn))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
