"""Génère les rapports par TD, en PDF à la charte EFREI et en Markdown.

Usage :
    pip install -r requirements-docs.txt
    python docs/rapports/pdf/build.py

Une seule source, contenu.py. Chaque TD donne docs/rapports/<slug>.pdf et
docs/rapports/<slug>.md, ce qui évite deux versions qui divergent.
"""
import re
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI))

from contenu import META_COMMUNE, TDS  # noqa: E402
from report_engine import build  # noqa: E402

SORTIE = ICI.parent
DATE = "1er décembre 2026"


INSECABLE = re.compile(r"(\d) (h|%|s|min|mm|Mo|Go|Gio|euros?)(?=\W|$)")
NBSP = "\u00a0"


def _insecable(x):
    """Espace insécable entre un nombre et son unité, sinon « 1,5 % » se coupe."""
    if isinstance(x, str):
        return INSECABLE.sub(lambda m: m.group(1) + NBSP + m.group(2), x)
    if isinstance(x, (list, tuple)):
        return type(x)(_insecable(v) for v in x)
    return x


def _spec(t: dict) -> dict:
    return {
        "title": _insecable(f"TD {t['num']}. {t['titre']}"),
        "subtitle": (f"Projet M2Ops, La gazette\nSéance du {t['date']}\n"
                     f"Compétences {t['competences']}"),
        "block_label": f"M2Ops, rapport du TD {t['num']}",
        "meta": [("Binôme", "Adam Beloucif, Emilien Morice"),
                 *[(k, v) for k, v in META_COMMUNE if k in ("Module", "Promotion")],
                 ("Date du rapport", DATE)],
        "tagline": _insecable(t["tagline"]),
        "content": [_insecable(it) for it in t["content"]],
        "toc": False,
    }


def _md_table(headers, rows) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def markdown(t: dict) -> str:
    lignes = [f"# TD {t['num']}. {t['titre']}", "",
              f"Séance du {t['date']}, compétences {t['competences']}. "
              f"Version PDF : [{t['slug']}.pdf]({t['slug']}.pdf).", "",
              f"*{t['tagline']}*", ""]
    for item in t["content"]:
        kind = item[0]
        if kind == "h1":
            lignes += [f"## {item[1]}", ""]
        elif kind == "p":
            lignes += [item[1], ""]
        elif kind == "table":
            lignes += _md_table(item[1], item[2])
            lignes += ["", f"*{item[4]}*" if len(item) > 4 and item[4] else "", ""]
        elif kind == "code":
            if len(item) > 2 and item[2]:
                lignes += [f"{item[2]} :", ""]
            lignes += ["```", item[1], "```", ""]
        elif kind == "callout":
            lignes += [f"> **{item[1]}** {item[2]}", ""]
        elif kind == "kpi":
            lignes += _md_table([lab for _, lab in item[1]], [[v for v, _ in item[1]]])
            lignes += [""]
    texte = "\n".join(lignes)
    while "\n\n\n" in texte:
        texte = texte.replace("\n\n\n", "\n\n")
    return texte.rstrip() + "\n"


if __name__ == "__main__":
    for t in TDS:
        pdf = SORTIE / f"{t['slug']}.pdf"
        pages = build(_spec(t), pdf)
        (SORTIE / f"{t['slug']}.md").write_text(markdown(t), encoding="utf-8", newline="\n")
        print(f"TD {t['num']:>2} : {pages} pages -> {pdf.name}")
