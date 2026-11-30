"""Etat des sources : derniere reussite, echecs consecutifs, mise en sommeil (TD 3).

La regle tient dans `apply_outcome`, une fonction pure testee sans base :
  - un passage reussi (200 ou 304) remet le compteur a zero et date la reussite ;
  - un echec (HTTP en erreur, flux illisible, reseau) incremente le compteur ;
  - au 3e echec consecutif (SLEEP_AFTER), la source passe `actif = false` :
    le collecteur ne l'appelle plus, et l'evenement `source_endormie` est journalise.
Une source endormie se reveille a la main, apres verification :

    python -m src.sources_state --liste
    python -m src.sources_state --reveiller "Le Monde"
"""

import argparse
import os
import sys

from src.reader import load_sources, source_id

SLEEP_AFTER = int(os.environ.get("SLEEP_AFTER", "3"))

FRESH = {
    "actif": True,
    "echecs_consecutifs": 0,
    "derniere_reussite": None,
    "derniere_erreur": None,
    "en_sommeil_depuis": None,
}


def apply_outcome(state: dict, ok: bool, now_iso: str, error: str | None = None,
                  threshold: int = SLEEP_AFTER) -> tuple[dict, bool]:
    """Nouvel etat apres un passage, et True si la source vient de s'endormir."""
    new = {**FRESH, **state}
    if ok:
        new.update(echecs_consecutifs=0, derniere_reussite=now_iso, derniere_erreur=None)
        return new, False
    new["echecs_consecutifs"] = int(new["echecs_consecutifs"] or 0) + 1
    new["derniere_erreur"] = error
    fell_asleep = new["actif"] and new["echecs_consecutifs"] >= threshold
    if fell_asleep:
        new.update(actif=False, en_sommeil_depuis=now_iso)
    return new, fell_asleep


# ---------------------------------------------------------------- base
def sync(conn, sources: list[dict]) -> None:
    """Inscrit les sources de sources.csv dans la table, sans toucher a leur etat."""
    rows = [
        (source_id(s["nom"]), s["nom"], s.get("type"), s.get("region"), s.get("acces") or "")
        for s in sources
    ]
    with conn, conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO sources (source_id, nom, type, region, url_flux)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (source_id) DO UPDATE SET
                nom = EXCLUDED.nom, type = EXCLUDED.type, region = EXCLUDED.region,
                url_flux = EXCLUDED.url_flux, mis_a_jour_le = now()
            """,
            rows,
        )


def load(conn) -> dict[str, dict]:
    """source_id -> etat (colonnes de la table sources)."""
    with conn, conn.cursor() as cur:
        cur.execute(
            "SELECT source_id, actif, echecs_consecutifs, derniere_reussite, derniere_erreur,"
            " en_sommeil_depuis, etag, last_modified FROM sources"
        )
        cols = [d[0] for d in cur.description]
        out = {}
        for row in cur.fetchall():
            r = dict(zip(cols, row, strict=True))
            for k in ("derniere_reussite", "en_sommeil_depuis"):
                r[k] = r[k].isoformat() if r[k] else None
            out[r.pop("source_id")] = r
        return out


def save(conn, sid: str, state: dict) -> None:
    with conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE sources SET actif = %s, echecs_consecutifs = %s, derniere_reussite = %s,
                derniere_erreur = %s, en_sommeil_depuis = %s, etag = %s, last_modified = %s,
                mis_a_jour_le = now()
            WHERE source_id = %s
            """,
            (
                state["actif"], state["echecs_consecutifs"], state["derniere_reussite"],
                state["derniere_erreur"], state["en_sommeil_depuis"], state.get("etag"),
                state.get("last_modified"), sid,
            ),
        )


def wake(conn, nom: str) -> bool:
    with conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE sources SET actif = true, echecs_consecutifs = 0, en_sommeil_depuis = NULL,"
            " mis_a_jour_le = now() WHERE source_id = %s",
            (source_id(nom),),
        )
        return cur.rowcount == 1


def main(argv=None) -> int:
    from src import storage

    p = argparse.ArgumentParser(description="Etat des sources")
    p.add_argument("--liste", action="store_true", help="afficher l'etat de chaque source")
    p.add_argument("--reveiller", metavar="NOM", help="remettre une source endormie en service")
    args = p.parse_args(argv)
    conn = storage.connect()
    try:
        storage.ensure_schema(conn)
        sync(conn, load_sources())
        if args.reveiller:
            ok = wake(conn, args.reveiller)
            print("reveillee" if ok else "source inconnue")
            return 0 if ok else 1
        for sid, st in sorted(load(conn).items()):
            mark = "actif " if st["actif"] else "DORT  "
            print(f"{mark} {sid:40} echecs={st['echecs_consecutifs']} "
                  f"reussite={st['derniere_reussite'] or '-'}")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
