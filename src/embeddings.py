"""Vectorisation des articles propres (TD 5), avec cache en base.

Un article n'est vectorise qu'une fois par modele : le vecteur est range dans la table
`embeddings` (propre_id, modele). Un run ne calcule que les articles nouveaux depuis le
precedent : sur la machine d'Emilien, 2 000 articles prennent environ 2 min a calculer,
quelques secondes a relire.

Le modele (paraphrase-multilingual-MiniLM-L12-v2, 384 dimensions) tourne sur CPU via
fastembed (ONNX, sans PyTorch). Il est telecharge une fois dans FASTEMBED_CACHE_PATH,
sur le volume de donnees : l'image reste en lecture seule.
"""

import os
from collections.abc import Callable, Iterable

import numpy as np

Embedder = Callable[[list[str]], np.ndarray]


def article_text(article: dict) -> str:
    extrait = article.get("extrait") or ""
    return f"{article['titre']}. {extrait}".strip()


def fastembed_embedder(model: str, batch: int = 64) -> Embedder:
    from fastembed import TextEmbedding

    cache = os.environ.get("FASTEMBED_CACHE_PATH")
    engine = TextEmbedding(model, cache_dir=cache) if cache else TextEmbedding(model)

    def embed(texts: list[str]) -> np.ndarray:
        return np.array(list(engine.embed(texts, batch_size=batch)), dtype=np.float32)

    return embed


def model_version(model: str) -> str:
    """Version du modele : fastembed epingle un fichier par nom, la version est le paquet."""
    try:
        from importlib.metadata import version

        return f"{model}@fastembed-{version('fastembed')}"
    except Exception:  # paquet absent (tests)
        return f"{model}@inconnue"


def load_cached(conn, ids: Iterable[int], model: str) -> dict[int, np.ndarray]:
    ids = list(ids)
    if not ids:
        return {}
    with conn, conn.cursor() as cur:
        cur.execute("SELECT propre_id, vecteur FROM embeddings WHERE modele = %s"
                    " AND propre_id = ANY(%s)", (model, ids))
        return {pid: np.asarray(vec, dtype=np.float32) for pid, vec in cur.fetchall()}


def store(conn, vectors: dict[int, np.ndarray], model: str) -> None:
    if not vectors:
        return
    with conn, conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO embeddings (propre_id, modele, vecteur) VALUES (%s, %s, %s)"
            " ON CONFLICT DO NOTHING",
            [(pid, model, [float(x) for x in vec]) for pid, vec in vectors.items()],
        )


def vectorize(conn, articles: list[dict], model: str, embed: Embedder) -> tuple[np.ndarray, int]:
    """Matrice des vecteurs dans l'ordre de `articles`, et le nombre calcule (hors cache)."""
    cached = load_cached(conn, (a["id"] for a in articles), model)
    missing = [a for a in articles if a["id"] not in cached]
    if missing:
        fresh = embed([article_text(a) for a in missing])
        new = {a["id"]: v for a, v in zip(missing, fresh, strict=True)}
        store(conn, new, model)
        cached.update(new)
    if not articles:
        return np.zeros((0, 0), dtype=np.float32), 0
    return np.vstack([cached[a["id"]] for a in articles]), len(missing)
