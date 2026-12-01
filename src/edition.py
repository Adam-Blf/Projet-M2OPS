"""L'edition du matin (TD 7) : construction depuis la base, controles bloquants en sortie.

`build` assemble l'edition du jour a partir du dernier run de themes non recale : les themes
classes par taille, 3 a 5 titres par theme (les plus proches du centre, de sources
differentes si possible) avec leur source et leur lien, et en pied la couverture (articles,
sources PQR et PQN, heure de generation, version du modele).

`check` dit pourquoi une edition ne doit pas paraitre. Une edition refusee n'est pas
publiee : l'edition d'hier reste a l'URL stable, et le refus est trace (table editions).

Le format de sortie est un contrat : schema documente dans docs/donnees.md, versionne par
`schema_version` (config/edition.yaml).
"""

from datetime import datetime, time, timedelta
from pathlib import Path

import yaml

from src.reader import PROJECT_ROOT
from src.resume import portee, resume
from src.themes import headline
from src.utils import PARIS

CONFIG = PROJECT_ROOT / "config" / "edition.yaml"


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def latest_run(conn, now: datetime) -> tuple[str, int] | None:
    """Dernier run de themes termine (ok ou revue) des dernieres 24 h, fait par la version
    en production : un run d'essai ou d'une version retiree n'alimente jamais l'edition."""
    with conn, conn.cursor() as cur:
        cur.execute("SELECT r.run_id, r.version_modele FROM runs r JOIN versions_modele v"
                    " ON v.version = r.version_modele AND v.statut = 'production'"
                    " WHERE r.etape = 'themes' AND r.statut = 'termine' AND r.debut > %s"
                    " ORDER BY r.debut DESC LIMIT 1", (now - timedelta(hours=24),))
        return cur.fetchone()


def pick_titles(rows: list[dict], n: int, distinct: bool) -> list[dict]:
    """Les n articles les plus proches du centre, une source a la fois tant que possible."""
    rows = sorted(rows, key=lambda r: -r["proximite"])
    if not distinct:
        return rows[:n]
    chosen, seen = [], set()
    for r in rows:
        if r["source"] not in seen:
            chosen.append(r)
            seen.add(r["source"])
        if len(chosen) == n:
            return chosen
    rest = [r for r in rows if r not in chosen]
    return chosen + rest[: n - len(chosen)]


def _plain(row: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, datetime) else v)
            for k, v in row.items() if k not in ("proximite", "extrait")}


def split_sections(themes: list[dict], cfg: dict) -> tuple[list[dict], list[dict]]:
    """Sujets de l'edition et section « En bref », a partir des histoires deja classees.

    Un sujet est une histoire reprise par au moins `sources_min_sujet` medias. Les faits divers
    et la justice n'y entrent que s'ils deviennent une affaire nationale (`sources_min_rubrique`) ;
    les autres vont en bref, un titre chacun, sans etre regroupes entre eux. Les histoires d'un
    seul media restent hors de l'edition."""
    sujets, bref = [], []
    par_rubrique: dict[str, int] = {}
    for th in themes:
        n = th.get("nb_sources") or len({r["source"] for r in th["_rows"]})
        rub = th.get("rubrique") or "Autres"
        fait_divers = rub in ("Faits divers", "Justice")
        seuil = cfg.get("sources_min_rubrique", {}).get(rub, cfg["sources_min_sujet"])
        place = (len(sujets) < cfg["themes_max"]
                 and par_rubrique.get(rub, 0) < cfg["sujets_par_rubrique"])
        if n >= seuil and place:
            sujets.append(th)
            par_rubrique[rub] = par_rubrique.get(rub, 0) + 1
        elif fait_divers and n >= 2 and len(bref) < cfg["en_bref_max"]:
            bref.append(th)
    return sujets, bref


def build(conn, now: datetime, cfg: dict) -> dict:
    found = latest_run(conn, now)
    run_id, version = found if found else (None, None)
    themes, en_bref = [], []
    with conn, conn.cursor() as cur:
        if run_id:
            cur.execute(
                """
                SELECT t.rang, t.nom, t.mots_cles, t.taille, t.rubrique, t.nb_sources,
                       p.titre, p.url_canonique, p.source, p.type, p.publie_le, a.proximite,
                       p.extrait
                FROM themes t JOIN articles_themes a ON a.theme_id = t.id
                JOIN articles_propres p ON p.id = a.propre_id
                WHERE t.run_id = %s ORDER BY t.rang
                """,
                (run_id,),
            )
            by_rank: dict[int, dict] = {}
            for (rang, nom, mots, taille, rub, n_src, titre, lien, source, typ, publie,
                 prox, extrait) in cur.fetchall():
                th = by_rank.setdefault(rang, {"rang": rang, "nom": nom, "mots_cles": mots,
                                               "taille": taille, "rubrique": rub or "Autres",
                                               "nb_sources": n_src, "_rows": []})
                th["_rows"].append({"titre": titre, "lien": lien, "source": source, "type": typ,
                                    "publie_le": publie, "proximite": prox, "extrait": extrait})
            sujets, bref = split_sections([by_rank[r] for r in sorted(by_rank)], cfg)
            for th in sujets:
                # le titre qui sert de manchette n'est pas repete en premier lien
                rows = th.pop("_rows")
                th["resume"] = resume(rows, th["nom"], cfg.get("phrases_resume", 2))
                th["portee"] = portee(rows)
                autres = [r for r in rows if headline(r["titre"]) != th["nom"]]
                if len(autres) >= cfg["titres_min_par_theme"]:
                    rows = autres
                picked = pick_titles(rows, cfg["titres_par_theme"], cfg["sources_differentes"])
                th["titres"] = [_plain(r) for r in picked]
                themes.append(th)
            for th in bref:
                th["titres"] = [_plain(r) for r in pick_titles(th.pop("_rows"), 1, True)]
                en_bref.append(th)
        cur.execute("SELECT count(*), count(DISTINCT source),"
                    " count(DISTINCT source) FILTER (WHERE type = 'PQR'),"
                    " count(DISTINCT source) FILTER (WHERE type = 'PQN')"
                    " FROM articles_propres WHERE publie_le > %s", (now - timedelta(hours=24),))
        n_articles, n_sources, n_pqr, n_pqn = cur.fetchone()
    return {
        "schema_version": cfg["schema_version"],
        "jour": now.astimezone(PARIS).date().isoformat(),
        "genere_le": now.isoformat(timespec="seconds"),
        "themes": themes,
        "en_bref": en_bref,
        "couverture": {"articles": n_articles, "sources": n_sources, "sources_pqr": n_pqr,
                       "sources_pqn": n_pqn},
        "modele": {"version": version, "run_id": run_id},
    }


def check(edition: dict, cfg: dict, now: datetime, hors_horaire: bool = False) -> list[str]:
    """Motifs de refus ; liste vide si l'edition peut paraitre.

    `hors_horaire` desactive le seul controle d'heure, pour un essai lance dans la journee
    (python -m src.matin --hors-horaire) ; l'enchainement planifie ne s'en sert jamais."""
    c = cfg["controles"]
    motifs = []
    if not edition["themes"]:
        motifs.append("aucun theme : pas de run de themes valide dans les 24 h")
    limite = now - timedelta(hours=c["fraicheur_heures"])
    liens = []
    for th in edition["themes"]:
        if len(th["titres"]) < cfg["titres_min_par_theme"]:
            motifs.append(f"theme {th['rang']} « {th['nom']} » : {len(th['titres'])} titre(s)")
        for t in th["titres"]:
            liens.append(t["lien"])
            if datetime.fromisoformat(t["publie_le"]) < limite:
                motifs.append(f"article de plus de {c['fraicheur_heures']} h : {t['lien']}")
    for th in edition.get("en_bref", []):
        for t in th["titres"]:
            liens.append(t["lien"])
            if datetime.fromisoformat(t["publie_le"]) < limite:
                motifs.append(f"article de plus de {c['fraicheur_heures']} h : {t['lien']}")
    doublons = {lien for lien in liens if liens.count(lien) > 1}
    if doublons:
        motifs.append(f"{len(doublons)} lien(s) en double : {sorted(doublons)[0]}")
    cov = edition["couverture"]
    for cle, seuil, quoi in (("articles", c["articles_min"], "articles"),
                             ("sources", c["sources_min"], "sources"),
                             ("sources_pqr", c["pqr_min"], "sources PQR"),
                             ("sources_pqn", c["pqn_min"], "sources PQN")):
        if cov[cle] < seuil:
            motifs.append(f"{cov[cle]} {quoi} couverts, minimum {seuil}")
    h, m = map(int, c["heure_limite"].split(":"))
    local = now.astimezone(PARIS)
    if not hors_horaire and local.time() > time(h, m):
        motifs.append(f"generation terminee a {local:%H:%M}, apres {c['heure_limite']}")
    return motifs
