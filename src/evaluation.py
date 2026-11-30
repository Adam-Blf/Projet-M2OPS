"""Evaluation automatique d'un run de themes (TD 6), en fonctions pures.

Sans verite terrain, on juge un regroupement sur des faits mesurables : seuils sur les
metriques internes (config/evaluation.yaml), et derive par rapport aux runs precedents.

Verdicts :
  - « ok »     : les seuils tiennent, rien d'anormal ;
  - « recale » : un seuil est franchi ; le run ne touche pas aux themes en base et une
                 version candidate recalee n'est pas promue ;
  - « revue »  : les seuils tiennent, mais une derive dure depuis plusieurs runs ; le run
                 passe, et quelqu'un doit regarder (ou re-regler) le modele.
"""

from pathlib import Path

import yaml

from src.reader import PROJECT_ROOT

CONFIG = PROJECT_ROOT / "config" / "evaluation.yaml"


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def check_thresholds(m: dict, seuils: dict) -> list[str]:
    """Motifs de recalage ; liste vide si tous les seuils tiennent."""
    out = []
    sil = m.get("silhouette")
    if sil is None or sil < seuils["silhouette_min"]:
        out.append(f"silhouette {sil} < {seuils['silhouette_min']}")
    if m.get("part_bruit", 1) > seuils["part_bruit_max"]:
        out.append(f"bruit {m.get('part_bruit')} > {seuils['part_bruit_max']}")
    if m.get("n_themes", 0) < seuils["n_themes_min"]:
        out.append(f"{m.get('n_themes', 0)} themes < {seuils['n_themes_min']}")
    if m.get("part_plus_gros_theme", 1) > seuils["part_plus_gros_theme_max"]:
        out.append(f"plus gros theme {m.get('part_plus_gros_theme')} > "
                   f"{seuils['part_plus_gros_theme_max']}")
    return out


def check_drift(m: dict, history: list[dict], derive: dict) -> list[str]:
    """Motifs de revue. `history` : metriques des runs precedents, le plus recent en premier."""
    out = []
    k = derive["runs_consecutifs"]
    recent = [m, *history[: k - 1]]
    if len(recent) == k and all((r.get("silhouette") or 0) < derive["silhouette_alerte"]
                                for r in recent):
        out.append(f"silhouette sous {derive['silhouette_alerte']} depuis {k} runs")
    last7 = [h["n_themes"] for h in history[:7] if h.get("n_themes")]
    if len(last7) >= k:
        mean = sum(last7) / len(last7)
        ecart = abs(m.get("n_themes", 0) - mean) / mean
        if ecart > derive["ecart_n_themes"]:
            # une seule journee atypique n'est pas une derive : il faut que le run precedent
            # soit deja hors de la plage
            prev = history[0].get("n_themes", mean)
            if abs(prev - mean) / mean > derive["ecart_n_themes"] / 2:
                out.append(f"nombre de themes {m.get('n_themes')} loin de la moyenne {mean:.0f}")
    return out


def verdict(m: dict, history: list[dict], cfg: dict) -> tuple[str, list[str]]:
    motifs = check_thresholds(m, cfg["seuils"])
    if motifs:
        return "recale", motifs
    drift = check_drift(m, history, cfg["derive"])
    return ("revue", drift) if drift else ("ok", [])
