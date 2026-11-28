"""Un run de regroupement (TD 5) : articles propres des dernieres 24 h -> themes en base.

Chaque run est trace dans la table `runs` : fenetre de donnees, nombre d'articles, hash de
l'entree, modele et version, parametres (config/clustering.yaml), metriques, artefacts
(themes nommes et affectations, aussi ecrits dans data/runs/<run_id>/), version du code.
On sait ainsi quel run a produit les themes en base : `themes.run_id`.

    python -m src.themes_run
    python -m src.themes_run --config config/clustering.yaml
"""

import argparse
import hashlib
import json
import os
import sys
import traceback
from datetime import timedelta
from pathlib import Path

import yaml

from src import embeddings, storage
from src.reader import PROJECT_ROOT
from src.themes import cluster, metrics, name_clusters, proximity
from src.utils import atomic_write_bytes, atomic_write_json, data_dir, log, now_utc

CONFIG = PROJECT_ROOT / "config" / "clustering.yaml"
STOPWORDS = PROJECT_ROOT / "config" / "stopwords_fr.txt"


def load_config(path: Path = CONFIG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_stopwords(path: Path = STOPWORDS) -> set[str]:
    return {w.strip() for w in path.read_text(encoding="utf-8").splitlines() if w.strip()}


def fetch_window(conn, start, end) -> list[dict]:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT id, titre, extrait, titre_cle FROM articles_propres"
                    " WHERE publie_le >= %s AND publie_le < %s ORDER BY id", (start, end))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def input_hash(articles: list[dict]) -> str:
    h = hashlib.sha256()
    for a in articles:
        h.update(f"{a['id']}|{a['titre_cle']}\n".encode())
    return h.hexdigest()


def start_run(conn, run_id: str, etape: str, **fields) -> None:
    cols = ["run_id", "etape", *fields]
    values = [run_id, etape, *(json.dumps(v) if isinstance(v, dict) else v
                               for v in fields.values())]
    with conn, conn.cursor() as cur:
        marks = ", ".join(["%s"] * len(cols))
        cur.execute(f"INSERT INTO runs ({', '.join(cols)}) VALUES ({marks})", values)


def finish_run(conn, run_id: str, statut: str, **fields) -> None:
    sets = ", ".join(f"{k} = %s" for k in fields)
    values = [json.dumps(v) if isinstance(v, dict) else v for v in fields.values()]
    with conn, conn.cursor() as cur:
        cur.execute(f"UPDATE runs SET statut = %s, fin = now(){', ' + sets if sets else ''}"
                    " WHERE run_id = %s", [statut, *values, run_id])


def store_themes(conn, run_id: str, articles, labels, names, prox) -> list[dict]:
    sizes = {}
    for lab in labels:
        if lab >= 0:
            sizes[int(lab)] = sizes.get(int(lab), 0) + 1
    ordered = sorted(sizes, key=lambda g: (-sizes[g], g))
    out = []
    with conn, conn.cursor() as cur:
        for rank, g in enumerate(ordered, 1):
            nom, mots = names[g]
            cur.execute("INSERT INTO themes (run_id, rang, nom, mots_cles, taille)"
                        " VALUES (%s, %s, %s, %s, %s) RETURNING id",
                        (run_id, rank, nom, mots, sizes[g]))
            tid = cur.fetchone()[0]
            members = [(tid, a["id"], float(p))
                       for a, lab, p in zip(articles, labels, prox, strict=True) if lab == g]
            cur.executemany("INSERT INTO articles_themes (theme_id, propre_id, proximite)"
                            " VALUES (%s, %s, %s)", members)
            out.append({"rang": rank, "nom": nom, "mots_cles": mots, "taille": sizes[g],
                        "articles": [m[1] for m in members]})
    return out


def run(conn, cfg: dict, embed=None, now=None) -> str:
    now = now or now_utc()
    run_id = now.strftime("themes-%Y%m%dT%H%M%SZ")
    start = now - timedelta(hours=cfg["fenetre_heures"])
    model = cfg["embeddings"]["modele"]
    articles = fetch_window(conn, start, now)
    start_run(conn, run_id, "themes", fenetre_debut=start, fenetre_fin=now,
              n_articles=len(articles), hash_entree=input_hash(articles), modele=model,
              modele_version=embeddings.model_version(model),
              code_version=os.environ.get("GIT_SHA", "dev"), parametres=cfg)
    try:
        embed = embed or embeddings.fastembed_embedder(model, cfg["embeddings"]["batch"])
        vectors, computed = embeddings.vectorize(conn, articles, model, embed)
        labels = cluster(vectors, cfg["hdbscan"]) if articles else []
        names = name_clusters([a["titre"] for a in articles], labels, load_stopwords(),
                              cfg["nommage"]["mots"], cfg["nommage"]["mots_dans_le_nom"])
        m = {**metrics(vectors, labels), "vecteurs_calcules": computed} if articles else {}
        themes = store_themes(conn, run_id, articles, labels, names, proximity(vectors, labels)
                              if articles else [])
        folder = data_dir() / "runs" / run_id
        atomic_write_json(folder / "themes.json", themes)
        rows = "\n".join(f"{a['id']},{int(lab)}" for a, lab in zip(articles, labels, strict=True))
        atomic_write_bytes(folder / "affectations.csv", f"propre_id,theme\n{rows}\n".encode())
        finish_run(conn, run_id, "termine", metriques=m,
                   artefacts={"themes": str(folder / "themes.json"),
                              "affectations": str(folder / "affectations.csv")})
        log("themes_run", run_id=run_id, **m)
        return run_id
    except Exception as exc:
        conn.rollback()
        finish_run(conn, run_id, "echec", erreur=f"{type(exc).__name__}: {exc}")
        log("themes_error", run_id=run_id, error=traceback.format_exc(limit=3))
        raise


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
    except Exception:
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
