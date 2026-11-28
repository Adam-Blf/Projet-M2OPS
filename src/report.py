"""Rapport de qualite du jour (TD 4), regenere a chaque passage du nettoyage.

Pour la journee (heure de Paris) : combien d'articles entres, gardes, rejetes ; les rejets
par regle et par source ; les cinq couples (regle, source) les plus frequents, avec un
exemple, pour reperer une regle trop gourmande. Archive en Markdown et en JSON :
data/rapports/qualite-AAAA-MM-JJ.md et .json.
"""

from datetime import datetime, time, timedelta
from pathlib import Path

from src.utils import PARIS, atomic_write_bytes, atomic_write_json, data_dir

SEUIL_TAUX_SOURCE = 0.8

UNION_DU_JOUR = """
  SELECT source_id, 1 AS garde FROM articles_propres
   WHERE nettoye_le >= %(s)s AND nettoye_le < %(e)s
  UNION ALL
  SELECT source_id, 0 FROM rejets WHERE rejete_le >= %(s)s AND rejete_le < %(e)s
"""


def day_bounds(now: datetime) -> tuple[datetime, datetime, str]:
    day = now.astimezone(PARIS).date()
    start = datetime.combine(day, time.min, tzinfo=PARIS)
    return start, start + timedelta(days=1), day.isoformat()


def collect_stats(conn, now: datetime) -> dict:
    start, end, day = day_bounds(now)
    p = {"s": start, "e": end}
    with conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM articles_propres"
                    " WHERE nettoye_le >= %(s)s AND nettoye_le < %(e)s", p)
        gardes = cur.fetchone()[0]
        cur.execute("SELECT regle, count(*) FROM rejets WHERE rejete_le >= %(s)s"
                    " AND rejete_le < %(e)s GROUP BY regle ORDER BY 2 DESC", p)
        par_regle = dict(cur.fetchall())
        cur.execute(f"WITH t AS ({UNION_DU_JOUR}) SELECT source_id, count(*), sum(garde)"
                    " FROM t GROUP BY source_id ORDER BY 2 DESC", p)
        par_source = {
            sid: {"entres": n, "gardes": g, "rejetes": n - g, "taux_rejet": round((n - g) / n, 3)}
            for sid, n, g in cur.fetchall()
        }
        cur.execute("SELECT regle, source_id, count(*), min(titre) FROM rejets"
                    " WHERE rejete_le >= %(s)s AND rejete_le < %(e)s"
                    " GROUP BY regle, source_id ORDER BY 3 DESC LIMIT 5", p)
        top5 = [{"regle": r, "source": s, "nombre": n, "exemple": ex}
                for r, s, n, ex in cur.fetchall()]
    rejetes = sum(par_regle.values())
    return {"jour": day, "genere_le": now.isoformat(timespec="seconds"),
            "entres": gardes + rejetes, "gardes": gardes, "rejetes": rejetes,
            "par_regle": par_regle, "par_source": par_source, "top5": top5}


def to_markdown(stats: dict) -> str:
    n = stats["entres"] or 1
    lines = [
        f"# Rapport de qualite du {stats['jour']}", "",
        f"Genere le {stats['genere_le']}.", "",
        "| Entres | Gardes | Rejetes | Taux de rejet |", "|---|---|---|---|",
        f"| {stats['entres']} | {stats['gardes']} | {stats['rejetes']} | "
        f"{stats['rejetes'] / n:.1%} |", "",
        "## Rejets par regle", "", "| Regle | Rejets | Part des entres |", "|---|---|---|",
    ]
    lines += [f"| {r} | {c} | {c / n:.1%} |" for r, c in stats["par_regle"].items()]
    lines += ["", "## Les cinq rejets les plus frequents", "",
              "| Regle | Source | Nombre | Exemple |", "|---|---|---|---|"]
    lines += [f"| {t['regle']} | {t['source']} | {t['nombre']} | {(t['exemple'] or '')[:80]} |"
              for t in stats["top5"]]
    lines += ["", "## Par source", "", "| Source | Entres | Gardes | Rejetes | Taux |",
              "|---|---|---|---|---|"]
    for sid, s in stats["par_source"].items():
        flag = " (au-dessus de 80 %)" if s["taux_rejet"] > SEUIL_TAUX_SOURCE else ""
        lines.append(f"| {sid} | {s['entres']} | {s['gardes']} | {s['rejetes']} | "
                     f"{s['taux_rejet']:.0%}{flag} |")
    return "\n".join(lines) + "\n"


def write_daily(conn, now: datetime, root: Path | None = None) -> list[Path]:
    stats = collect_stats(conn, now)
    folder = (root or data_dir()) / "rapports"
    md = folder / f"qualite-{stats['jour']}.md"
    js = folder / f"qualite-{stats['jour']}.json"
    atomic_write_bytes(md, to_markdown(stats).encode("utf-8"))
    atomic_write_json(js, stats)
    return [md, js]
