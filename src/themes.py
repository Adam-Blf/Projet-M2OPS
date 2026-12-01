"""Regroupement et nommage des themes (TD 5), en fonctions pures testees sans base.

- `cluster` : HDBSCAN sur les vecteurs normalises (distance cosinus). HDBSCAN trouve seul
  le nombre de themes, qui change chaque jour, et range dans le bruit (-1) les articles
  qui ne ressemblent a aucun autre : la plupart des articles du jour sont uniques.
- `name_clusters` : c-TF-IDF, les mots qui distinguent un theme des autres, pas les plus
  frequents (sinon tous les themes s'appelleraient « France »).
- `metrics` : nombre de themes, taille mediane et maximale, part de bruit, silhouette.
"""

import re
from collections import Counter

import numpy as np
from sklearn.cluster import HDBSCAN
from sklearn.metrics import silhouette_score

from src.normalize import title_key

NOISE = -1
_WORDS = re.compile(r"[^\W\d_]+(?:['-][^\W\d_]+)*", re.UNICODE)


def normalize_rows(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    return x / np.where(norms == 0, 1, norms)


def cluster(vectors: np.ndarray, params: dict) -> np.ndarray:
    """Etiquette de theme par article (-1 = bruit). Deterministe a entree egale."""
    if len(vectors) < params["min_cluster_size"]:
        return np.full(len(vectors), NOISE)
    model = HDBSCAN(
        min_cluster_size=params["min_cluster_size"],
        min_samples=params.get("min_samples"),
        metric=params.get("metric", "cosine"),
        cluster_selection_method=params.get("cluster_selection_method", "eom"),
        copy=True,
    )
    return model.fit_predict(normalize_rows(vectors))


def tokens(text: str, stopwords: set[str], surfaces: Counter | None = None) -> list[str]:
    """Cles des mots (minuscules sans accents) ; `surfaces` compte leurs formes d'origine,
    pour nommer « legislatives » avec ses accents."""
    out = []
    for word in _WORDS.findall(text or ""):
        for part in re.split(r"['-]", word):
            key = title_key(part)
            if len(key) > 2 and key not in stopwords:
                out.append(key)
                if surfaces is not None:
                    surfaces[(key, part.lower())] += 1
    return out


def name_clusters(texts: list[str], labels: np.ndarray, stopwords: set[str], n_words: int,
                  in_name: int) -> dict[int, tuple[str, list[str]]]:
    """Theme -> (nom, mots-cles) par c-TF-IDF : frequence dans le theme, ponderee par la rarete
    du mot dans les autres themes."""
    groups = sorted(set(labels) - {NOISE})
    counts = {g: Counter() for g in groups}
    surfaces: Counter = Counter()
    for text, lab in zip(texts, labels, strict=True):
        if lab != NOISE:
            counts[lab].update(tokens(text, stopwords, surfaces))
    best = {}
    for (key, form), _n in sorted(surfaces.items(), key=lambda kv: -kv[1]):
        best.setdefault(key, form)
    # c-TF-IDF (formule de BERTopic) : tf du mot dans le theme * log(1 + A / f), A = nombre
    # moyen de mots par theme, f = frequence totale du mot dans tous les themes
    total_freq: Counter = Counter()
    for c in counts.values():
        total_freq.update(c)
    avg_len = float(np.mean([sum(c.values()) for c in counts.values()])) if groups else 1.0
    out = {}
    for g in groups:
        total = sum(counts[g].values()) or 1
        scores = {w: (c / total) * np.log(1 + avg_len / total_freq[w])
                  for w, c in counts[g].items() if c >= 2}
        keys = [w for w, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))][:n_words]
        words = [best.get(k, k) for k in keys]
        out[g] = (" ".join(words[:in_name]).capitalize() or f"Theme {g}", words)
    return out


# rubrique ou mention en tete de titre : « Justice. », « VÉRIF' - », « EN DIRECT - »...
_PREFIXE = re.compile(
    r"^\s*(?:[A-ZÀ-Ý'’ ]{3,25}\s*[-:|]"                       # « VÉRIF' - », « EN DIRECT : »
    r"|[A-ZÀ-Ý][\wà-ÿ'’-]{2,}(?: [\wà-ÿ'’-]+){0,2}\.)\s+"     # « Justice. », « Coupe de France. »
)


def headline(title: str, max_len: int = 140) -> str:
    """Titre d'article rendu presentable comme titre de theme : sans rubrique en tete,
    sans espace superflue, coupe proprement au mot."""
    t = _PREFIXE.sub("", (title or "").strip(), count=1)
    t = re.sub(r"\s+", " ", t).strip(" -|:")
    if len(t) > max_len:
        t = t[:max_len].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return t[:1].upper() + t[1:]


def headlines(titles: list[str], vectors: np.ndarray, labels: np.ndarray) -> dict[int, str]:
    """Theme -> le titre de l'article le plus proche du centre (le plus representatif),
    comme le ferait un redacteur : une vraie phrase, pas une liste de mots-cles."""
    x = normalize_rows(vectors)
    out = {}
    for g in sorted(set(labels) - {NOISE}):
        idx = np.flatnonzero(labels == g)
        center = normalize_rows(x[idx].mean(axis=0, keepdims=True))[0]
        best = idx[int(np.argmax(x[idx] @ center))]
        out[int(g)] = headline(titles[best])
    return out


def metrics(vectors: np.ndarray, labels: np.ndarray) -> dict:
    sizes = Counter(int(x) for x in labels if x != NOISE)
    n = len(labels)
    mask = labels != NOISE
    sil = None
    if len(sizes) > 1:
        sil = float(silhouette_score(normalize_rows(vectors)[mask], labels[mask], metric="cosine"))
    values = sorted(sizes.values(), reverse=True)
    return {
        "n_articles": n,
        "n_themes": len(sizes),
        "part_bruit": round(float((~mask).sum() / n), 4) if n else 0.0,
        "taille_mediane": float(np.median(values)) if values else 0.0,
        "taille_max": values[0] if values else 0,
        "part_plus_gros_theme": round(values[0] / n, 4) if values and n else 0.0,
        "silhouette": round(sil, 4) if sil is not None else None,
    }


def proximity(vectors: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """Cosinus de chaque article au centre de son theme (0 pour le bruit)."""
    x = normalize_rows(vectors)
    out = np.zeros(len(labels))
    for g in set(labels) - {NOISE}:
        idx = labels == g
        center = normalize_rows(x[idx].mean(axis=0, keepdims=True))[0]
        out[idx] = x[idx] @ center
    return out
