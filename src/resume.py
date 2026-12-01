"""Resume extractif d'un sujet de l'edition (01/12), sans LLM.

Le TD 1 range « resumer les articles avec un LLM » hors du sujet, et la gazette ne garde
des editeurs que des extraits de 200 caracteres au plus. Le resume est donc fait de ces
extraits : les plus proches du centre de l'histoire, un par media, sans redite, chacun
attribue a sa source. Rien n'est reformule, rien n'est invente.
"""

import re

from src.normalize import title_key

_BRUIT = re.compile(r"\s*(?:\[\s*\.\.\.\s*\]|\[…\]|…|\.\.\.|Lire la suite.*|Read more.*)\s*$",
                    re.IGNORECASE)


def nettoie(extrait: str | None) -> str:
    """Extrait RSS presentable : sans « [...] » ni « Lire la suite », coupe a la derniere
    phrase complete s'il y en a une."""
    t = re.sub(r"\s+", " ", extrait or "").strip()
    t = _BRUIT.sub("", t).strip()
    if t.endswith((".", "!", "?", "»", '"')):
        return t
    fin = max(t.rfind(". "), t.rfind("! "), t.rfind("? "))
    if fin > 40:
        return t[: fin + 1]
    # extrait coupe a 200 caracteres au milieu d'un mot : on s'arrete au dernier mot entier
    return t.rsplit(" ", 1)[0].rstrip(",;:") + "…" if " " in t else t


def _mots(t: str) -> set[str]:
    return {m for m in title_key(t).split() if len(m) > 3}


def _redite(a: str, b: str, seuil: float) -> bool:
    ma, mb = _mots(a), _mots(b)
    return bool(ma and mb) and len(ma & mb) / len(ma | mb) >= seuil


def resume(rows: list[dict], titre: str, n_phrases: int = 2, longueur_min: int = 50,
           seuil_redite: float = 0.5) -> list[dict]:
    """Jusqu'a `n_phrases` extraits {texte, source}, du plus central au moins central, un par
    media, sans redite entre eux ni avec le titre du sujet."""
    choisis: list[dict] = []
    medias: set[str] = set()
    for r in sorted(rows, key=lambda r: -r.get("proximite", 0.0)):
        texte = nettoie(r.get("extrait"))
        if len(texte) < longueur_min or r["source"] in medias:
            continue
        if _redite(texte, titre, 0.8) or any(_redite(texte, c["texte"], seuil_redite)
                                             for c in choisis):
            continue
        choisis.append({"texte": texte, "source": r["source"]})
        medias.add(r["source"])
        if len(choisis) == n_phrases:
            break
    return choisis


def portee(rows: list[dict]) -> dict:
    """Combien de medias en parlent, dont combien de regionaux et de nationaux."""
    par_media = {r["source"]: r.get("type") for r in rows}
    types = list(par_media.values())
    return {"medias": len(par_media), "pqr": types.count("PQR"), "pqn": types.count("PQN")}
