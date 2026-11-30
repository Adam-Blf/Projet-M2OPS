"""Controles de qualite sur les donnees reelles (TD 4), apres chaque passage du nettoyage.

Ce ne sont pas des tests de code (ceux-la sont dans la CI) : ce sont des faits verifies
sur la base de production. Assertions maison plutot qu'un outil dedie (Great Expectations,
Soda) : six requetes SQL lisibles, aucune dependance, et le TD 8 n'a qu'un fichier de
metriques a collecter. Justification complete dans docs/qualite.md.

Sorties :
  - data/metrics/qualite.prom : metriques au format texte Prometheus (lu au TD 8) ;
  - data/logs/controles.jsonl : une ligne par passage ;
  - une alerte vers ALERT_WEBHOOK_URL (Discord ou Slack) quand un controle passe au rouge,
    et une seule : l'etat precedent est garde dans data/state/controles.json, on ne
    re-alerte pas toutes les 30 minutes pour le meme fait.
"""

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta

import httpx

from src.report import SEUIL_TAUX_SOURCE, day_bounds
from src.utils import append_jsonl, atomic_write_bytes, atomic_write_json, data_dir, log


@dataclass
class Check:
    id: str
    ok: bool
    valeur: float
    detail: str


# Taux de rejet par source : seules les regles de CONTENU comptent. Un article perime ou un
# doublon n'est pas un defaut de la source (un hebdomadaire a beaucoup d'articles de plus de
# 48 h dans son flux, une agence est reprise par dix titres). Ajustement du 2026-11-28,
# explique dans docs/qualite.md.
HORS_TAUX = ("R12_perime", "R13_doublon_exact", "R14_doublon_proche")
TAUX_CONTENU = """
  SELECT source_id, 1 AS garde FROM articles_propres
   WHERE nettoye_le >= %(s)s AND nettoye_le < %(e)s
  UNION ALL
  SELECT source_id, 0 FROM rejets WHERE rejete_le >= %(s)s AND rejete_le < %(e)s
   AND regle <> ALL(%(hors)s)
"""


def _scalar(cur, sql, params=None):
    cur.execute(sql, params)
    return cur.fetchone()[0]


def evaluate(conn, now: datetime) -> list[Check]:
    start, end, _ = day_bounds(now)
    p = {"s": start, "e": end, "futur": now + timedelta(hours=1), "hors": list(HORS_TAUX)}
    with conn, conn.cursor() as cur:
        futur = _scalar(cur, "SELECT count(*) FROM articles_propres WHERE publie_le > %(futur)s", p)
        vides = _scalar(cur, "SELECT count(*) FROM articles_propres WHERE btrim(titre) = ''")
        cur.execute(f"WITH t AS ({TAUX_CONTENU}) SELECT source_id, 1 - avg(garde) FROM t"
                    " GROUP BY source_id HAVING count(*) >= 10", p)
        trop = sorted(s for s, taux in cur.fetchall() if taux > SEUIL_TAUX_SOURCE)
        dernier = _scalar(cur, "SELECT max(nettoye_le) FROM articles_propres")
        endormies = _scalar(cur, "SELECT count(*) FROM sources WHERE NOT actif")
        estimees = float(_scalar(cur, "SELECT coalesce(avg(date_estimee::int), 0) FROM"
                                 " articles_propres WHERE nettoye_le >= %(s)s"
                                 " AND nettoye_le < %(e)s", p))
    age_h = max(0.0, (now - dernier).total_seconds() / 3600) if dernier else 999.0
    return [
        Check("aucune_date_future", futur == 0, futur, f"{futur} article(s) date(s) dans le futur"),
        Check("aucun_titre_vide", vides == 0, vides, f"{vides} titre(s) vide(s)"),
        Check("taux_rejet_source_max_80", not trop, len(trop),
              "sources au-dessus de 80 % de rejet (regles de contenu) : "
              + (", ".join(trop) or "aucune")),
        Check("fraicheur_moins_de_2h", age_h < 2, round(age_h, 2),
              f"dernier article propre il y a {age_h:.1f} h"),
        Check("aucune_source_endormie", endormies == 0, endormies,
              f"{endormies} source(s) endormie(s)"),
        Check("dates_estimees_max_20", estimees <= 0.2, round(estimees, 3),
              f"{estimees:.0%} des articles du jour sans date de publication"),
    ]


def to_prometheus(checks: list[Check], now: datetime) -> str:
    out = ["# HELP gazette_qualite_controle_ok 1 si le controle est vert, 0 sinon",
           "# TYPE gazette_qualite_controle_ok gauge"]
    out += [f'gazette_qualite_controle_ok{{controle="{c.id}"}} {int(c.ok)}' for c in checks]
    out += ["# HELP gazette_qualite_controle_valeur valeur mesuree par le controle",
            "# TYPE gazette_qualite_controle_valeur gauge"]
    out += [f'gazette_qualite_controle_valeur{{controle="{c.id}"}} {c.valeur}' for c in checks]
    out += ["# TYPE gazette_qualite_derniere_execution_secondes gauge",
            f"gazette_qualite_derniere_execution_secondes {int(now.timestamp())}"]
    return "\n".join(out) + "\n"


def alert(text: str, url: str | None = None) -> bool:
    """Poste vers un webhook Discord ou Slack ; sans URL configuree, journalise seulement."""
    url = url if url is not None else os.environ.get("ALERT_WEBHOOK_URL", "")
    if not url:
        log("alerte_sans_canal", level="warning", message=text)
        return False
    try:
        r = httpx.post(url, json={"content": text, "text": text}, timeout=10)
        r.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        log("alerte_echec", level="error", error=f"{type(exc).__name__}: {exc}")
        return False


def newly_red(checks: list[Check], previous: dict) -> list[Check]:
    """Controles rouges maintenant et verts (ou inconnus) au passage precedent."""
    return [c for c in checks if not c.ok and previous.get(c.id, True)]


def run(conn, now: datetime) -> int:
    root = data_dir()
    checks = evaluate(conn, now)
    atomic_write_bytes(root / "metrics" / "qualite.prom", to_prometheus(checks, now).encode())
    state_file = root / "state" / "controles.json"
    previous = json.loads(state_file.read_text()) if state_file.exists() else {}
    red = newly_red(checks, previous)
    if red:
        alert("La gazette, controle qualite en rouge :\n"
              + "\n".join(f"- {c.id} : {c.detail}" for c in red))
    atomic_write_json(state_file, {c.id: c.ok for c in checks})
    line = {"ts": now.isoformat(timespec="seconds"),
            "controles": {c.id: {"ok": c.ok, "valeur": c.valeur} for c in checks},
            "alertes": [c.id for c in red]}
    append_jsonl(root / "logs" / "controles.jsonl", line)
    log("controles", **{k: v for k, v in line.items() if k != "ts"})
    return 0
