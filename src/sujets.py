"""D'un theme HDBSCAN a des histoires, puis a des rubriques (refonte du 01/12).

Le constat sur les donnees du 01/12 : l'encodeur rapproche les articles du meme genre, pas
de la meme histoire. HDBSCAN fabriquait donc des rubriques (« accidents », « incendies »,
« viols ») qui melangeaient des affaires sans lien. Trois regles deterministes corrigent ca,
sans LLM (le TD 5 demande un seul modele, un seul algorithme, des parametres dans un fichier) :

- `split_by_entities` : dans un theme, deux articles restent ensemble s'ils partagent un nom
  propre non generique (lieu, personne) ou s'ils sont presque identiques ;
- `merge_stories` : deux histoires dont les centres se ressemblent ET qui partagent un nom
  propre sont la meme histoire coupee en deux ;
- `rubrique` : vote des rubriques RSS ramenees a huit, sinon le centre de rubrique le plus
  proche, appris sur les articles etiquetes du jour.
"""

import re
from collections import Counter

import numpy as np

NOISE = -1
RUBRIQUES = ("Politique", "International", "Économie", "Société", "Justice", "Sport",
             "Culture", "Faits divers")

# rubriques RSS (texte libre, 356 valeurs le 01/12) ramenees a huit ; premier motif gagnant.
# La justice passe avant les faits divers : un proces national n'est pas un fait divers.
# L'international passe avant la politique : « Monde - Politique » parle d'un autre pays.
REGLES = (
    ("Justice", r"justice|proc[eè]s|tribunal|judiciaire"),
    ("Faits divers", r"fait|divers|accident|police|insolite|drame"),
    ("International", r"international|monde|europe|afrique|am[ée]rique|moyen-orient|ukraine"
                      r"|asie|guerre|[ée]tranger|espagne|italie|allemagne|royaume-uni|[ée]tats-unis"
                      r"|\bchine|russie|isra[ëe]l|\biran\b|liban|syrie|gaza"
                      r"|\binde\b|japon|br[ée]sil"),
    ("Politique", r"politi|[ée]lection|pr[ée]sidentielle|gouvernement"),
    ("Économie", r"[ée]conom|conso|agricult|emploi|entreprise|bourse|immobilier|social"),
    ("Sport", r"sport|football|rugby|basket|tennis|cyclisme|handball|ligue"),
    ("Culture", r"culture|m[ée]dias|loisir|cin[ée]ma|musique|livre|people|divertissement"),
    ("Société", r"soci[ée]t[ée]|sant[ée]|[ée]ducation|environnement|transport|religion|climat"),
)

_STOP = frozenset(
    "le la les un une des du de d l au aux et ou en a à il elle on ils ce cette ces son sa ses "
    "qui que quoi pour par sur dans avec sans plus après avant comme mais pas ne se est sont "
    "lors vers chez entre face selon".split()
)
_MOT = re.compile(r"[A-ZÀ-Ý][\wà-ÿ'’-]+")


def rubrique_rss(texte: str | None) -> str | None:
    t = (texte or "").lower()
    for nom, motif in REGLES:
        if re.search(motif, t):
            return nom
    return None


def entities(title: str) -> set[str]:
    """Noms propres d'un titre : mots a majuscule hors debut de segment (lieux, personnes,
    sigles), en minuscules."""
    out = set()
    for segment in re.split(r"[:.!?«»\"]\s*", title or ""):
        premier = segment.split()[0].strip("«»\"'") if segment.split() else ""
        for mot in _MOT.findall(segment):
            if mot == premier:
                continue
            cle = mot.lower().strip("'’-")
            if len(cle) > 2 and cle not in _STOP:
                out.add(cle)
    return out


def generic_entities(all_entities: list[set[str]], labels: np.ndarray,
                     max_groupes: int) -> set[str]:
    """Noms propres qui ne designent pas une histoire : ceux qu'on retrouve dans beaucoup de
    groupes differents (France, Paris). La frequence seule ne suffit pas : le 01/12, « Sarkozy »
    revenait dans 2 % des titres parce que tout le monde parlait de la meme affaire, et le
    traiter comme generique coupait l'histoire du jour en morceaux."""
    groupes: dict[str, set[int]] = {}
    for ents, lab in zip(all_entities, labels, strict=True):
        if lab != NOISE:
            for e in ents:
                groupes.setdefault(e, set()).add(int(lab))
    return {e for e, g in groupes.items() if len(g) > max_groupes}


def _union_find(n: int):
    parent = list(range(n))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(a: int, b: int) -> None:
        parent[root(b)] = root(a)

    return root, join


def split_by_entities(idx: np.ndarray, x: np.ndarray, ents: list[set[str]], generic: set[str],
                      sim_min: float, sim_jumeaux: float) -> list[list[int]]:
    """Composantes connexes d'un theme : lien si nom propre partage (non generique) et
    cosinus >= sim_min, ou si cosinus >= sim_jumeaux (meme depeche reprise)."""
    idx = [int(i) for i in idx]
    root, join = _union_find(len(idx))
    sim = x[idx] @ x[idx].T
    for a in range(len(idx)):
        for b in range(a + 1, len(idx)):
            shared = (ents[idx[a]] & ents[idx[b]]) - generic
            if sim[a, b] >= sim_jumeaux or (shared and sim[a, b] >= sim_min):
                join(a, b)
    comps: dict[int, list[int]] = {}
    for k, i in enumerate(idx):
        comps.setdefault(root(k), []).append(i)
    return list(comps.values())


def merge_stories(stories: list[list[int]], x: np.ndarray, ents: list[set[str]],
                  generic: set[str], sim_centres: float) -> list[list[int]]:
    """Fusionne les histoires jumelles : centres proches ET un nom propre en commun."""
    if len(stories) < 2:
        return stories
    centres = np.vstack([x[s].mean(axis=0) for s in stories])
    centres /= np.linalg.norm(centres, axis=1, keepdims=True)
    noms = [set().union(*(ents[i] for i in s)) - generic for s in stories]
    sim = centres @ centres.T
    root, join = _union_find(len(stories))
    for a in range(len(stories)):
        for b in range(a + 1, len(stories)):
            if sim[a, b] >= sim_centres and noms[a] & noms[b]:
                join(a, b)
    out: dict[int, list[int]] = {}
    for k, s in enumerate(stories):
        out.setdefault(root(k), []).extend(s)
    return list(out.values())


def rescue_noise(stories: list[list[int]], labels: np.ndarray, x: np.ndarray,
                 ents: list[set[str]], generic: set[str], sim_min: float) -> list[list[int]]:
    """Rattache un article laisse au bruit par HDBSCAN a l'histoire dont il partage un nom
    propre (non generique) et dont il est assez proche. Le 01/12, 51 des 74 titres sur
    Sarkozy etaient restes au bruit."""
    if not stories:
        return stories
    centres = np.vstack([x[s].mean(axis=0) for s in stories])
    centres /= np.linalg.norm(centres, axis=1, keepdims=True)
    noms = [set().union(*(ents[i] for i in s)) - generic for s in stories]
    out = [list(s) for s in stories]
    for i in np.flatnonzero(labels == NOISE):
        mine = ents[i] - generic
        if not mine:
            continue
        sims = centres @ x[i]
        candidats = [k for k in range(len(stories)) if noms[k] & mine and sims[k] >= sim_min]
        if candidats:
            out[max(candidats, key=lambda k: sims[k])].append(int(i))
    return out


def stories_labels(labels: np.ndarray, x: np.ndarray, titles: list[str],
                   params: dict) -> np.ndarray:
    """Etiquettes HDBSCAN -> etiquettes d'histoires (renumerotees, -1 = bruit)."""
    ents = [entities(t) for t in titles]
    generic = generic_entities(ents, labels, params.get("groupes_nom_generique", 4))
    stories = []
    for g in sorted(set(labels) - {NOISE}):
        stories += split_by_entities(np.flatnonzero(labels == g), x, ents, generic,
                                     params.get("sim_min", 0.55), params.get("sim_jumeaux", 0.8))
    stories = merge_stories(stories, x, ents, generic, params.get("sim_centres", 0.85))
    stories = rescue_noise(stories, labels, x, ents, generic, params.get("sim_rattache", 0.6))
    taille_min = params.get("taille_min", 2)
    out = np.full(len(labels), NOISE)
    kept = sorted((s for s in stories if len(s) >= taille_min), key=lambda s: min(s))
    for k, s in enumerate(kept):
        out[s] = k
    return out


def rubric_centres(x: np.ndarray, rss: list[str | None]) -> dict[str, np.ndarray]:
    """Centre de chaque rubrique, appris sur les articles du jour qui en portent une."""
    out = {}
    for nom in RUBRIQUES:
        idx = [i for i, r in enumerate(rss) if r == nom]
        if idx:
            c = x[idx].mean(axis=0)
            out[nom] = c / np.linalg.norm(c)
    return out


def rubrique(members: list[int], x: np.ndarray, rss: list[str | None],
             centres: dict[str, np.ndarray]) -> str:
    """Vote des rubriques RSS s'il est net ou nettement en tete, sinon le centre de rubrique le
    plus proche."""
    votes = Counter(rss[i] for i in members if rss[i])
    if votes:
        nom, n = votes.most_common(1)[0]
        if n >= max(2, 0.4 * len(members)):
            return nom
        # pas de majorite nette mais une avance franche : 21 votes contre 11 sur l'Espagne
        second = votes.most_common(2)[1][1] if len(votes) > 1 else 0
        if n >= 3 and n >= 1.5 * second:
            return nom
    if not centres:
        return "Société"
    c = x[members].mean(axis=0)
    c /= np.linalg.norm(c)
    return max(centres, key=lambda nom: float(centres[nom] @ c))
