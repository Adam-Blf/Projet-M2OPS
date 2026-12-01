"""Rendu et publication de l'edition (TD 7).

Archive : data/editions/AAAA-MM-JJ.json et .html, une paire par jour publie.
URL stable : data/editions/index.html et edition.json pointent toujours sur la derniere
edition PUBLIEE. Une edition refusee n'y touche jamais : les lecteurs gardent celle d'hier.
Les fichiers sont servis tels quels par le Deployment `edition` (Terraform, TD 7).

Le HTML ne charge rien d'exterieur : aucun script, aucun CDN, ses deux polices sont copiees a
cote des pages (`fonts/`). Chaque texte venu d'un flux est echappe avant d'entrer dans la page.
Style : `src/gazette_css.py`.
"""

import html
import json
import shutil
from datetime import datetime
from pathlib import Path

from src.gazette_css import CSS, RUBRIQUE_CLASSE
from src.utils import PARIS, atomic_write_bytes, data_dir

FONTS = Path(__file__).parent / "assets" / "fonts"

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
        "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def _date_fr(day: str) -> str:
    d = datetime.fromisoformat(day)
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}"


def safe_href(url: str) -> str:
    """Seuls http et https deviennent des liens : un « javascript: » venu d'un flux passerait
    l'echappement HTML."""
    return html.escape(url, quote=True) if url.startswith(("https://", "http://")) else "#"


ORDRE_RUBRIQUES = ("Politique", "International", "Économie", "Société", "Justice", "Sport",
                   "Culture", "Faits divers", "Autres")


def _nombre(n: int) -> str:
    """3 101, avec l'espace fine insecable du francais."""
    return f"{n:,}".replace(",", " ")


def _classe(rub: str) -> str:
    return RUBRIQUE_CLASSE.get(rub, "autres")


def _sujet(th: dict, rub: str) -> str:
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
    chiffres = (f'<p class="portee">{po["pqr"]} régionaux, {po["pqn"]} nationaux</p>'
                if po else "")
    lus = len(th["titres"])
    return (f'<article><div class="tete"><span class="pastille">{e(rub)}</span>'
            f'<span class="medias"><b>{n}</b>{quoi}</span></div>'
            f'<h3>{e(th["nom"])}</h3>{resume}{chiffres}'
            f'<details><summary>Lire les {lus} articles</summary><ul>{items}</ul></details>'
            "</article>")


def render_html(ed: dict) -> str:
    """Sujets groupes par rubrique (classes par nombre de medias dans chaque rubrique), puis
    les faits divers en bref, un titre chacun."""
    e = html.escape
    parts, nav = [], []
    rubriques = {}
    for th in ed["themes"]:
        rubriques.setdefault(th.get("rubrique") or "Autres", []).append(th)
    for rub in sorted(rubriques, key=lambda r: ORDRE_RUBRIQUES.index(r)
                      if r in ORDRE_RUBRIQUES else len(ORDRE_RUBRIQUES)):
        c = _classe(rub)
        nav.append(f'<li><a class="pastille" style="--c:var(--{c})" href="#{c}">{e(rub)}</a></li>')
        parts.append(f'<section id="{c}" style="--c:var(--{c})"><h2>{e(rub)}</h2>'
                     f'<div class="grille">{"".join(_sujet(t, rub) for t in rubriques[rub])}'
                     "</div></section>")
    bref = [th for th in ed.get("en_bref") or [] if th["titres"]]
    if bref:
        nav.append('<li><a class="pastille" href="#en-bref">En bref</a></li>')
        items = "".join(
            f'<li><span><a href="{safe_href(th["titres"][0]["lien"])}" rel="noopener">'
            f'{e(th["nom"])}</a> <span class="src">{e(th["titres"][0]["source"])}</span>'
            "</span></li>" for th in bref)
        parts.append(f'<section id="en-bref" class="bref"><h2>En bref</h2><ol>{items}</ol>'
                     "</section>")
    cov, mod = ed["couverture"], ed["modele"]
    genere = datetime.fromisoformat(ed["genere_le"]).astimezone(PARIS)
    jour = e(_date_fr(ed["jour"]))
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>La gazette du {jour}</title>
<link rel="preload" href="fonts/anybody.woff2" as="font" type="font/woff2" crossorigin>
<style>{CSS}</style></head>
<body><main>
<header><div class="une"><h1>La gazette</h1><div class="date">{jour}</div></div>
<ul class="chiffres"><li><b>{len(ed["themes"])}</b>sujets</li>
<li><b>{_nombre(cov["articles"])}</b>articles</li><li><b>{cov["sources"]}</b>sources</li></ul>
<nav aria-label="Rubriques"><ul>{"".join(nav)}</ul></nav></header>
{"".join(parts)}
<footer>{_nombre(cov["articles"])} articles de {cov["sources"]} sources
({cov["sources_pqr"]} régionales, {cov["sources_pqn"]} nationales) sur 24 h.
Générée à {genere:%H:%M}. Modèle version {e(str(mod["version"]))}, run {e(str(mod["run_id"]))}.
Titres et liens des éditeurs, résumés faits de deux extraits attribués.
<a href="archives.html">Éditions précédentes</a>.</footer>
</main></body></html>
"""


def render_archives(days: list[str]) -> str:
    items = "".join(f'<li><a href="{d}.html">{html.escape(_date_fr(d))}</a></li>'
                    for d in sorted(days, reverse=True))
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>La gazette, archives</title><style>{CSS}</style></head><body><main>"
            f'<header><div class="une"><h1>Archives</h1><div class="date">'
            f'<a href="index.html">Édition du jour</a></div></div></header>'
            f'<ul class="archives">{items}</ul></main></body></html>\n')


def _copie_polices(dest: Path) -> None:
    """Les pages chargent fonts/*.woff2 en chemin relatif : on les pose a cote, une fois."""
    dest.mkdir(parents=True, exist_ok=True)
    for f in FONTS.glob("*.woff2"):
        cible = dest / f.name
        if not cible.exists() or cible.stat().st_size != f.stat().st_size:
            shutil.copyfile(f, cible)
            cible.chmod(0o644)


def publish(ed: dict, root: Path | None = None) -> Path:
    """Archive l'edition du jour et la place a l'URL stable. Retourne le fichier HTML."""
    folder = (root or data_dir()) / "editions"
    _copie_polices(folder / "fonts")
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
