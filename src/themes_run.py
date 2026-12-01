"""Un passage du regroupement (TD 5 et 6) : articles propres des dernieres 24 h -> themes.

Au demarrage, le pipeline lit le registre (src/registry.py), pas des parametres en dur :
  1. le jeu de parametres de config/clustering.yaml (celui de l'image) est inscrit s'il est
     nouveau, comme « candidat » ;
  2. un candidat est evalue sur les donnees du jour (config/evaluation.yaml) : s'il passe les
     seuils, il est promu en production, sinon il est recale ; promotion et recalage sont
     journalises, sans geste humain ;
  3. sinon, c'est la version en production qui tourne.
Un run recale ne touche pas aux themes en base : les themes du dernier bon run restent.

Chaque run est trace dans la table `runs` : fenetre, hash de l'entree, modele, version du
registre, parametres, metriques, verdict et motifs, artefacts, version du code.

    python -m src.themes_run
"""

import argparse
import hashlib
import json
import os
import sys
import traceback
from datetime import timedelta
from pathlib import Path

import numpy as np
import yaml

from src import embeddings, evaluation, registry, storage
from src.reader import PROJECT_ROOT
from src.sujets import rubric_centres, rubrique, rubrique_rss, stories_labels
from src.themes import cluster, headlines, metrics, name_clusters, normalize_rows, proximity
from src.utils import atomic_write_bytes, atomic_write_json, data_dir, log, now_utc

CONFIG = PROJECT_ROOT / "config" / "clustering.yaml"
STOPWORDS = PROJECT_ROOT / "config" / "stopwords_fr.txt"


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_stopwords(path: Path = STOPWORDS) -> set[str]:
    return {w.strip() for w in path.read_text(encoding="utf-8").splitlines() if w.strip()}


def fetch_window(conn, start, end) -> list[dict]:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT id, titre, extrait, titre_cle, source, rubrique FROM articles_propres"
                    " WHERE publie_le >= %s AND publie_le < %s ORDER BY id", (start, end))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def input_hash(articles: list[dict]) -> str:
    h = hashlib.sha256()
    for a in articles:
        h.update(f"{a['id']}|{a['titre_cle']}\n".encode())
    return h.hexdigest()


def _json(v):
    return json.dumps(v) if isinstance(v, dict | list) else v


def start_run(conn, run_id: str, etape: str, **fields) -> None:
    cols = ["run_id", "etape", *fields]
    marks = ", ".join(["%s"] * len(cols))
    with conn, conn.cursor() as cur:
        cur.execute(f"INSERT INTO runs ({', '.join(cols)}) VALUES ({marks})",
                    [run_id, etape, *map(_json, fields.values())])


def finish_run(conn, run_id: str, statut: str, **fields) -> None:
    sets = "".join(f", {k} = %s" for k in fields)
    with conn, conn.cursor() as cur:
        cur.execute(f"UPDATE runs SET statut = %s, fin = now(){sets} WHERE run_id = %s",
                    [statut, *map(_json, fields.values()), run_id])


def recent_metrics(conn, limit: int = 7) -> list[dict]:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT metriques FROM runs WHERE etape = 'themes' AND statut = 'termine'"
                    " ORDER BY debut DESC LIMIT %s", (limit,))
        return [r[0] for r in cur.fetchall()]


def _rubriques(articles, vectors, labels) -> dict[int, str]:
    """Rubrique de chaque histoire : vote des rubriques RSS, sinon centre le plus proche."""
    x = normalize_rows(vectors)
    rss = [rubrique_rss(a.get("rubrique")) for a in articles]
    centres = rubric_centres(x, rss)
    return {int(g): rubrique(list(np.flatnonzero(labels == g)), x, rss, centres)
            for g in set(labels) if g >= 0}


def store_themes(conn, run_id: str, articles, labels, names, prox,
                 rubriques: dict[int, str] | None = None) -> list[dict]:
    sizes: dict[int, int] = {}
    for lab in labels:
        if lab >= 0:
            sizes[int(lab)] = sizes.get(int(lab), 0) + 1
    out = []
    with conn, conn.cursor() as cur:
        sources = {g: len({a.get("source") for a, lab in zip(articles, labels, strict=True)
                           if lab == g}) for g in sizes}
        # rang : nombre de medias qui en parlent, puis taille (une histoire reprise partout
        # passe avant un sujet qu'un seul titre decline en dix articles)
        for rank, g in enumerate(sorted(sizes, key=lambda g: (-sources[g], -sizes[g], g)), 1):
            nom, mots = names[g]
            n_sources = sources[g]
            rub = (rubriques or {}).get(g)
            cur.execute("INSERT INTO themes (run_id, rang, nom, mots_cles, taille, rubrique,"
                        " nb_sources) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                        (run_id, rank, nom, mots, sizes[g], rub, n_sources))
            tid = cur.fetchone()[0]
            members = [(tid, a["id"], float(p))
                       for a, lab, p in zip(articles, labels, prox, strict=True) if lab == g]
            cur.executemany("INSERT INTO articles_themes (theme_id, propre_id, proximite)"
                            " VALUES (%s, %s, %s)", members)
            out.append({"rang": rank, "nom": nom, "mots_cles": mots, "taille": sizes[g],
                        "rubrique": rub, "nb_sources": n_sources,
                        "articles": [m[1] for m in members]})
    return out


def run_version(conn, articles, params: dict, version: int, embed, now, eval_cfg) -> dict:
    """Un run avec un jeu de parametres donne : regroupe, evalue, stocke si non recale."""
    run_id = f"themes-{now:%Y%m%dT%H%M%S}-v{version}"
    model = params["embeddings"]["modele"]
    start_run(conn, run_id, "themes", fenetre_debut=now - timedelta(hours=params["fenetre_heures"]),
              fenetre_fin=now, n_articles=len(articles), hash_entree=input_hash(articles),
              modele=model, modele_version=embeddings.model_version(model),
              code_version=os.environ.get("GIT_SHA", "dev"), parametres=params,
              version_modele=version)
    try:
        embed = embed or embeddings.fastembed_embedder(model, params["embeddings"]["batch"])
        vectors, computed = embeddings.vectorize(conn, articles, model, embed)
        labels = cluster(vectors, params["hdbscan"])
        if params.get("histoires"):
            # themes HDBSCAN -> histoires : decoupage par noms propres, fusion des jumelles
            labels = stories_labels(labels, normalize_rows(vectors),
                                    [a["titre"] for a in articles], params["histoires"])
        m = {**metrics(vectors, labels), "vecteurs_calcules": computed}
        verdict, motifs = evaluation.verdict(m, recent_metrics(conn), eval_cfg)
        artefacts = {}
        if verdict != "recale":
            titres = [a["titre"] for a in articles]
            names = name_clusters(titres, labels, load_stopwords(),
                                  params["nommage"]["mots"], params["nommage"]["mots_dans_le_nom"])
            if params["nommage"].get("titre_representatif", False):
                # le nom devient le titre le plus representatif ; les mots-cles restent
                tete = headlines(titres, vectors, labels)
                names = {g: (tete[g], mots) for g, (_nom, mots) in names.items()}
            themes = store_themes(conn, run_id, articles, labels, names,
                                  proximity(vectors, labels), _rubriques(articles, vectors, labels))
            folder = data_dir() / "runs" / run_id
            atomic_write_json(folder / "themes.json", themes)
            rows = "\n".join(f"{a['id']},{int(lab)}"
                             for a, lab in zip(articles, labels, strict=True))
            atomic_write_bytes(folder / "affectations.csv", f"propre_id,theme\n{rows}\n".encode())
            artefacts = {"themes": str(folder / "themes.json"),
                         "affectations": str(folder / "affectations.csv")}
        finish_run(conn, run_id, "termine" if verdict != "recale" else "recale", metriques=m,
                   verdict=verdict, motifs=motifs, artefacts=artefacts)
        log("themes_run", run_id=run_id, version=version, verdict=verdict, motifs=motifs, **m)
        return {"run_id": run_id, "verdict": verdict, "motifs": motifs}
    except Exception as exc:
        conn.rollback()
        finish_run(conn, run_id, "echec", erreur=f"{type(exc).__name__}: {exc}")
        log("themes_error", run_id=run_id, error=traceback.format_exc(limit=3))
        raise


def run(conn, cfg: dict, embed=None, now=None, eval_cfg: dict | None = None) -> str:
    """Passage complet : registre, candidat eventuel, puis version en production."""
    now = now or now_utc()
    eval_cfg = eval_cfg or evaluation.load_config()
    articles = fetch_window(conn, now - timedelta(hours=cfg["fenetre_heures"]), now)
    origine = f"config@{os.environ.get('GIT_SHA', 'dev')}"
    version, statut = registry.register(conn, cfg, origine)
    if statut == "candidat":
        res = run_version(conn, articles, cfg, version, embed, now, eval_cfg)
        if res["verdict"] != "recale":
            registry.promote(conn, version, "pipeline (evaluation automatique)",
                             f"run {res['run_id']} : {res['verdict']}", res["run_id"])
            return res["run_id"]
        registry.reject(conn, version, "pipeline (evaluation automatique)",
                        "; ".join(res["motifs"]), res["run_id"])
    prod = registry.production(conn)
    if prod is None:
        raise RuntimeError("aucune version en production, et le candidat est recale")
    return run_version(conn, articles, prod[1], prod[0], embed, now, eval_cfg)["run_id"]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Regroupement des articles du jour en themes")
    p.add_argument("--config", type=Path, default=CONFIG)
    args = p.parse_args(argv)
    try:
        conn = storage.connect()
        storage.ensure_schema(conn)
    except Exception as exc:
        log("themes_error", error=f"base injoignable : {exc}".strip())
        return 1
    try:
        run(conn, load_config(args.config))
        return 0
    except Exception as exc:
        log("themes_error", error=f"{type(exc).__name__}: {exc}")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
