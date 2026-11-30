"""L'enchainement du matin (TD 7), lance par le CronJob `matin` sans geste humain :

    regroupement evalue (src/themes_run) -> edition (src/edition) -> controles -> publication

Chaque etape est chronometree. Les durees, les volumes et l'heure de publication partent en
metriques Prometheus (data/metrics/edition.prom, collecte au TD 8) et dans la table
`editions`. Une edition refusee par les controles n'est pas publiee : l'edition d'hier reste
a l'URL stable, le refus est trace avec ses motifs et signale sur le canal d'alerte.

    python -m src.matin                  # ce que fait le CronJob
    python -m src.matin --hors-horaire   # essai dans la journee (controle d'heure ignore)
"""

import argparse
import json
import sys
import time

from src import controls, edition, storage, themes_run
from src.publish import publish
from src.utils import PARIS, atomic_write_bytes, data_dir, log, now_utc


def record(conn, ed: dict, statut: str, motifs: list[str], duree: float, fichier: str | None):
    with conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO editions (jour, statut, motifs, run_themes, version_modele,
                schema_version, n_themes, n_articles, genere_le, publie_le, duree_s, fichier)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s,
                    CASE WHEN %s = 'publiee' THEN now() END, %s, %s)
            ON CONFLICT (jour) DO UPDATE SET statut = EXCLUDED.statut, motifs = EXCLUDED.motifs,
                run_themes = EXCLUDED.run_themes, version_modele = EXCLUDED.version_modele,
                n_themes = EXCLUDED.n_themes, n_articles = EXCLUDED.n_articles,
                genere_le = EXCLUDED.genere_le,
                publie_le = coalesce(EXCLUDED.publie_le, editions.publie_le),
                duree_s = EXCLUDED.duree_s, fichier = coalesce(EXCLUDED.fichier, editions.fichier)
            """,
            (ed["jour"], statut, json.dumps(motifs), ed["modele"]["run_id"],
             ed["modele"]["version"], ed["schema_version"], len(ed["themes"]),
             ed["couverture"]["articles"], ed["genere_le"], statut, duree, fichier),
        )


def metrics_text(durees: dict, ed: dict, publiee: bool, now) -> str:
    out = ["# TYPE gazette_etape_duree_secondes gauge"]
    out += [f'gazette_etape_duree_secondes{{etape="{k}"}} {v:.2f}' for k, v in durees.items()]
    out += ["# TYPE gazette_edition_publiee gauge", f"gazette_edition_publiee {int(publiee)}",
            "# TYPE gazette_edition_themes gauge", f"gazette_edition_themes {len(ed['themes'])}",
            "# TYPE gazette_edition_articles gauge",
            f"gazette_edition_articles {ed['couverture']['articles']}",
            "# TYPE gazette_edition_sources gauge",
            f"gazette_edition_sources {ed['couverture']['sources']}"]
    if publiee:
        out += ["# TYPE gazette_edition_publication_timestamp_secondes gauge",
                f"gazette_edition_publication_timestamp_secondes {int(now.timestamp())}"]
    return "\n".join(out) + "\n"


def run(conn, hors_horaire: bool = False, embed=None) -> tuple[str, list[str]]:
    cfg = edition.load_config()
    durees, t0 = {}, time.monotonic()
    try:
        themes_run.run(conn, themes_run.load_config(), embed=embed)
    except Exception as exc:  # pas de themes neufs : l'edition dira si les anciens suffisent
        log("matin_themes_echec", level="error", error=f"{type(exc).__name__}: {exc}")
    durees["regroupement"] = time.monotonic() - t0

    t1 = time.monotonic()
    now = now_utc()
    ed = edition.build(conn, now, cfg)
    durees["edition"] = time.monotonic() - t1
    motifs = edition.check(ed, cfg, now_utc(), hors_horaire)
    fichier = None
    t2 = time.monotonic()
    if not motifs:
        fichier = str(publish(ed))
    durees["publication"] = time.monotonic() - t2
    durees["total"] = time.monotonic() - t0
    statut = "refusee" if motifs else "publiee"
    record(conn, ed, statut, motifs, durees["total"], fichier)
    atomic_write_bytes(data_dir() / "metrics" / "edition.prom",
                       metrics_text(durees, ed, not motifs, now_utc()).encode())
    log("edition", statut=statut, jour=ed["jour"], motifs=motifs, themes=len(ed["themes"]),
        **{f"duree_{k}_s": round(v, 1) for k, v in durees.items()})
    if motifs:
        controls.alert(f"La gazette du {ed['jour']} n'est PAS publiee ("
                       f"{now_utc().astimezone(PARIS):%H:%M}) :\n"
                       + "\n".join(f"- {m}" for m in motifs))
    return statut, motifs


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Enchainement du matin : themes, edition, publication")
    p.add_argument("--hors-horaire", action="store_true",
                   help="essai dans la journee : ignore le seul controle d'heure")
    args = p.parse_args(argv)
    try:
        conn = storage.connect()
        storage.ensure_schema(conn)
    except Exception as exc:
        log("matin_error", error=f"base injoignable : {exc}".strip())
        return 1
    try:
        statut, _ = run(conn, args.hors_horaire)
        return 0 if statut == "publiee" else 3
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
