"""Rendu et publication de l'edition (TD 7).

Archive : data/editions/AAAA-MM-JJ.json et .html, une paire par jour publie.
URL stable : data/editions/index.html et edition.json pointent toujours sur la derniere
edition PUBLIEE. Une edition refusee n'y touche jamais : les lecteurs gardent celle d'hier.
Les fichiers sont servis tels quels par le Deployment `edition` (Terraform, TD 7).

Le HTML est autonome : aucune police, aucun script, aucune feuille de style externe, et
chaque texte venu d'un flux est echappe avant d'entrer dans la page.
"""

import html
import json
from datetime import datetime
from pathlib import Path

from src.utils import PARIS, atomic_write_bytes, data_dir

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
        "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

CSS = """
:root{--fond:#fbfaf7;--encre:#1c1b19;--doux:#5d5a53;--trait:#d9d5cc;--accent:#8a1c1c}
@media (prefers-color-scheme:dark){:root{--fond:#161514;--encre:#ece8e1;--doux:#a8a399;
--trait:#3a3733;--accent:#e0817d}}
*{box-sizing:border-box}body{margin:0;background:var(--fond);color:var(--encre);
font:17px/1.55 "Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif}
main{max-width:46rem;margin:0 auto;padding:2rem 1rem 4rem}
header{border-bottom:3px double var(--encre);padding-bottom:1rem;margin-bottom:1.5rem}
h1{font-size:2.6rem;line-height:1;margin:0;letter-spacing:-.02em}
.date{color:var(--doux);margin-top:.4rem}.date::first-letter{text-transform:uppercase}
section{border-bottom:1px solid var(--trait);padding:1.1rem 0}
h2{font-size:.85rem;margin:0 0 .6rem;text-transform:uppercase;letter-spacing:.12em;
color:var(--accent)}
article{margin:.2rem 0 1rem}h3{font-size:1.2rem;line-height:1.3;margin:0 0 .4rem}
h3 small{color:var(--doux);font-weight:normal;font-size:.8rem;white-space:nowrap}
.bref li{margin:.45rem 0}
.resume{margin:.2rem 0 .3rem}.portee{color:var(--doux);font-size:.85rem;margin:0 0 .4rem}
ul{margin:0;padding-left:1.1rem}li{margin:.3rem 0}a{color:var(--encre);text-underline-offset:3px}
a:hover,a:focus{color:var(--accent)}.src{color:var(--doux);font-size:.85rem}
footer{color:var(--doux);font-size:.85rem;margin-top:2rem}
"""


def _date_fr(day: str) -> str:
    d = datetime.fromisoformat(day)
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}"


def safe_href(url: str) -> str:
    """Seuls http et https deviennent des liens : un « javascript: » venu d'un flux passerait
    l'echappement HTML."""
    return html.escape(url, quote=True) if url.startswith(("https://", "http://")) else "#"


ORDRE_RUBRIQUES = ("Politique", "International", "Économie", "Société", "Justice", "Sport",
                   "Culture", "Faits divers", "Autres")


def _sujet(th: dict) -> str:
    e = html.escape
    items = "".join(
        f'<li><a href="{safe_href(t["lien"])}" rel="noopener">{e(t["titre"])}</a>'
        f' <span class="src">{e(t["source"])}</span></li>' for t in th["titres"])
    n = th.get("nb_sources") or th["taille"]
    quoi = "médias" if th.get("nb_sources") else "articles"
    phrases = " ".join(f'{e(p["texte"])} <span class="src">({e(p["source"])})</span>'
                       for p in th.get("resume") or [])
    resume = f'<p class="resume">{phrases}</p>' if phrases else ""
    po = th.get("portee")
    chiffres = (f'<p class="portee">Repris par {po["medias"]} médias, dont {po["pqr"]} '
                f'régionaux et {po["pqn"]} nationaux.</p>') if po else ""
    return (f'<article><h3>{e(th["nom"])} <small>{n} {quoi}</small></h3>'
            f"{resume}{chiffres}<ul>{items}</ul></article>")


def render_html(ed: dict) -> str:
    """Sujets groupes par rubrique (classes par nombre de medias dans chaque rubrique), puis
    les faits divers en bref, un titre chacun."""
    e = html.escape
    parts = []
    rubriques = {}
    for th in ed["themes"]:
        rubriques.setdefault(th.get("rubrique") or "Autres", []).append(th)
    for rub in sorted(rubriques, key=lambda r: ORDRE_RUBRIQUES.index(r)
                      if r in ORDRE_RUBRIQUES else len(ORDRE_RUBRIQUES)):
        parts.append(f'<section><h2>{e(rub)}</h2>{"".join(_sujet(t) for t in rubriques[rub])}'
                     "</section>")
    bref = ed.get("en_bref") or []
    if bref:
        items = "".join(
            f'<li><a href="{safe_href(th["titres"][0]["lien"])}" rel="noopener">{e(th["nom"])}</a>'
            f' <span class="src">{e(th["titres"][0]["source"])}</span></li>'
            for th in bref if th["titres"])
        parts.append(f'<section class="bref"><h2>En bref</h2><ul>{items}</ul></section>')
    cov, mod = ed["couverture"], ed["modele"]
    genere = datetime.fromisoformat(ed["genere_le"]).astimezone(PARIS)
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>La gazette du {e(_date_fr(ed["jour"]))}</title>
<style>{CSS}</style></head>
<body><main>
<header><h1>La gazette</h1><div class="date">{e(_date_fr(ed["jour"]))}</div></header>
{"".join(parts)}
<footer>{cov["articles"]} articles de {cov["sources"]} sources ({cov["sources_pqr"]} regionales,
{cov["sources_pqn"]} nationales) sur 24 h. Generee a {genere:%H:%M}. Modele version
{e(str(mod["version"]))}, run {e(str(mod["run_id"]))}. Titres et liens des editeurs, aucun texte
d'article reproduit. <a href="archives.html">Editions precedentes</a>.</footer>
</main></body></html>
"""


def render_archives(days: list[str]) -> str:
    items = "".join(f'<li><a href="{d}.html">{html.escape(_date_fr(d))}</a></li>'
                    for d in sorted(days, reverse=True))
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>La gazette, archives</title><style>{CSS}</style></head><body><main>"
            f'<header><h1>Archives</h1><div class="date"><a href="index.html">Edition du jour'
            f"</a></div></header><ul>{items}</ul></main></body></html>\n")


def publish(ed: dict, root: Path | None = None) -> Path:
    """Archive l'edition du jour et la place a l'URL stable. Retourne le fichier HTML."""
    folder = (root or data_dir()) / "editions"
    page, data = render_html(ed).encode("utf-8"), json.dumps(ed, ensure_ascii=False,
                                                             indent=2).encode("utf-8")
    dated = folder / f"{ed['jour']}.html"
    atomic_write_bytes(dated, page)
    atomic_write_bytes(folder / f"{ed['jour']}.json", data)
    atomic_write_bytes(folder / "index.html", page)
    atomic_write_bytes(folder / "edition.json", data)
    days = [p.stem for p in folder.glob("????-??-??.html")]
    atomic_write_bytes(folder / "archives.html", render_archives(days).encode("utf-8"))
    return dated
