"""Evaluation d'une configuration dans la CI (TD 6), sur les donnees d'hier.

La CI n'a pas acces a la base de production. On lui donne un instantane des vecteurs des
articles d'hier : des nombres seulement (384 par article), aucun texte de presse, donc rien
qui republie un titre. Le regroupement et ses metriques ne dependent que des vecteurs.

    # sur la machine de production (ou en local), une fois par semaine ou avant une PR :
    python -m src.eval_ci --export tests/fixtures/eval/vecteurs-hier.npz

    # dans la CI, sur la configuration de la PR :
    python -m src.eval_ci tests/fixtures/eval/vecteurs-hier.npz

Code de sortie 1 si la configuration est recalee : la PR ne peut pas etre fusionnee.
"""

import argparse
import json
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np

from src import embeddings, evaluation, themes_run
from src.themes import cluster, metrics
from src.utils import now_utc


def export(conn, cfg: dict, out: Path, now=None) -> int:
    now = now or now_utc()
    articles = themes_run.fetch_window(conn, now - timedelta(hours=cfg["fenetre_heures"]), now)
    model = cfg["embeddings"]["modele"]
    cached = embeddings.load_cached(conn, (a["id"] for a in articles), model)
    vectors = np.vstack([cached[a["id"]] for a in articles if a["id"] in cached])
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, vecteurs=vectors.astype(np.float16), modele=model,
                        fin=now.isoformat(timespec="seconds"))
    return len(vectors)


def evaluate(snapshot: Path, cfg: dict, eval_cfg: dict) -> tuple[str, list[str], dict]:
    data = np.load(snapshot)
    if str(data["modele"]) != cfg["embeddings"]["modele"]:
        return "recale", [f"instantane fait avec {data['modele']}, la configuration demande "
                          f"{cfg['embeddings']['modele']} : regenerer l'instantane"], {}
    vectors = data["vecteurs"].astype(np.float32)
    m = metrics(vectors, cluster(vectors, cfg["hdbscan"]))
    motifs = evaluation.check_thresholds(m, eval_cfg["seuils"])
    return ("recale" if motifs else "ok"), motifs, m


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("instantane", type=Path)
    p.add_argument("--export", action="store_true", help="ecrire l'instantane depuis la base")
    args = p.parse_args(argv)
    cfg = themes_run.load_config()
    if args.export:
        from src import storage

        conn = storage.connect()
        try:
            print(f"{export(conn, cfg, args.instantane)} vecteurs ecrits dans {args.instantane}")
        finally:
            conn.close()
        return 0
    verdict, motifs, m = evaluate(args.instantane, cfg, evaluation.load_config())
    print(json.dumps({"verdict": verdict, "motifs": motifs, "metriques": m}, indent=2,
                     ensure_ascii=False))
    return 0 if verdict == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
