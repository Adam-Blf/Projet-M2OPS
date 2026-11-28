"""Nettoyage (boite 3 du pipeline) : articles_bruts -> articles_propres ou rejets.

A chaque passage, apres la collecte :
  1. prend les articles bruts pas encore traites (ni propres ni rejetes) ;
  2. les normalise (src/normalize.py) ;
  3. applique les regles d'exclusion (src/rules.py), puis le dedoublonnage exact et
     approche contre les articles gardes des 48 dernieres heures ;
  4. ecrit chaque article dans articles_propres ou dans rejets (avec sa regle) ;
  5. regenere le rapport de qualite du jour (src/report.py) ;
  6. lance les controles de qualite sur les donnees reelles (src/controls.py).

Idempotent : un article deja traite ne l'est jamais deux fois (brut_id unique).

    python -m src.clean
    python -m src.clean --dry-run      # compte sans ecrire
"""

import argparse
import sys
from collections import Counter
from datetime import timedelta

from src import controls, report, storage
from src.normalize import normalize_article
from src.rules import FRAICHEUR, Deduplicator, first_match
from src.utils import log, now_utc

PENDING = """
SELECT b.id, b.url_canonique, b.titre, b.extrait, b.publie_le, b.rubrique, b.source_id,
       b.source, b.type, b.region, b.collecte_le
FROM articles_bruts b
LEFT JOIN articles_propres p ON p.brut_id = b.id
LEFT JOIN rejets r ON r.brut_id = b.id
WHERE p.id IS NULL AND r.id IS NULL
ORDER BY coalesce(b.publie_le, b.collecte_le), b.id
"""


def fetch_pending(conn) -> list[dict]:
    with conn, conn.cursor() as cur:
        cur.execute(PENDING)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]


def fetch_recent_keys(conn, since) -> list[tuple[int, str]]:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT id, titre_cle FROM articles_propres WHERE publie_le >= %s ORDER BY id",
                    (since,))
        return cur.fetchall()


Decision = tuple[dict, str | None, int | None]


def decide(articles: list[dict], dedup: Deduplicator, now) -> list[Decision]:
    """(article normalise, regle ou None, id du doublon garde) ; pure, testee sans base.

    Les articles gardes dans ce lot recoivent un id provisoire negatif, remplace a
    l'insertion : un doublon interne au lot pointe donc vers son original.
    """
    out = []
    for i, raw in enumerate(articles):
        art = normalize_article(raw)
        rule = first_match(art, now)
        dup_of = None
        if rule is None:
            found = dedup.match(art["titre_cle"])
            if found:
                rule, dup_of = found
            else:
                dedup.add(-(i + 1), art["titre_cle"])
        out.append((art, rule, dup_of))
    return out


def write(conn, decisions, run_id: str) -> Counter:
    counts: Counter = Counter()
    real_id: dict[int, int] = {}
    with conn, conn.cursor() as cur:
        for i, (art, rule, dup_of) in enumerate(decisions):
            if rule is None:
                cur.execute(
                    """
                    INSERT INTO articles_propres (brut_id, url_canonique, titre, titre_cle,
                        extrait, publie_le, date_estimee, rubrique, source_id, source, type,
                        region, run_id)
                    VALUES (%(id)s, %(url_canonique)s, %(titre)s, %(titre_cle)s, %(extrait)s,
                        %(publie_le)s, %(date_estimee)s, %(rubrique)s, %(source_id)s,
                        %(source)s, %(type)s, %(region)s, %(run_id)s)
                    ON CONFLICT DO NOTHING RETURNING id
                    """,
                    {**art, "run_id": run_id},
                )
                row = cur.fetchone()
                if row:
                    real_id[-(i + 1)] = row[0]
                    counts["gardes"] += 1
                    continue
                rule = "R13_doublon_exact"  # meme URL canonique deja gardee
            if dup_of is not None and dup_of < 0:
                dup_of = real_id.get(dup_of)
            cur.execute(
                "INSERT INTO rejets (brut_id, regle, doublon_de, source_id, titre, run_id)"
                " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (brut_id) DO NOTHING",
                (art["id"], rule, dup_of, art["source_id"], art["titre"][:300], run_id),
            )
            counts[rule] += 1
    return counts


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Nettoyage des articles bruts")
    p.add_argument("--dry-run", action="store_true", help="compter sans ecrire")
    p.add_argument("--no-controls", action="store_true", help="ne pas lancer les controles")
    args = p.parse_args(argv)
    now = now_utc()
    run_id = now.strftime("clean-%Y%m%dT%H%M%SZ")
    try:
        conn = storage.connect()
        storage.ensure_schema(conn)
    except Exception as exc:
        log("clean_error", error=f"base injoignable : {exc}".strip())
        return 1
    try:
        pending = fetch_pending(conn)
        dedup = Deduplicator(fetch_recent_keys(conn, now - FRAICHEUR - timedelta(hours=1)))
        decisions = decide(pending, dedup, now)
        if args.dry_run:
            counts = Counter("gardes" if r is None else r for _, r, _ in decisions)
            log("clean_end", run_id=run_id, dry_run=True, entres=len(pending), **counts)
            return 0
        counts = write(conn, decisions, run_id)
        log("clean_end", run_id=run_id, entres=len(pending), **counts)
        paths = report.write_daily(conn, now)
        log("rapport_qualite", fichiers=[str(x) for x in paths])
        if not args.no_controls:
            return controls.run(conn, now)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
