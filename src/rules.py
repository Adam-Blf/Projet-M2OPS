"""Regles d'exclusion (TD 4), chacune avec un identifiant pour que le rapport compte par regle.

Les regles sont lisibles et bornees : un motif ancre (mot entier, debut de titre) ou une
liste de rubriques, jamais un modele. Chaque regle est documentee dans docs/qualite.md
avec son pourquoi et un exemple reel, et testee avec ses contre-exemples.

`first_match(article, now)` rend la premiere regle qui ecarte l'article, ou None.
Le dedoublonnage, qui depend des articles deja gardes, est dans `Deduplicator`.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

TITRE_MIN = 15  # caracteres
FUTUR_TOLERANCE = timedelta(hours=1)
FRAICHEUR = timedelta(hours=48)
JACCARD_SEUIL = 0.8
MOTS_MIN_JACCARD = 5  # en dessous, deux titres courts se ressemblent trop facilement


def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


HOROSCOPE = _rx(r"\bhoroscope\b|\bastrologi")
JEUX = _rx(r"^quiz\b|\bjeu[- ]concours\b|\bjouez et gagnez\b|"
           r"\br[ée]sultats? du (loto|tirage|keno|euromillions)\b|"
           r"\bmots (fl[ée]ch[ée]s|crois[ée]s)\b")
# bulletin du jour seulement (un jour de semaine ou une date) : « Meteo : froid intense,
# -8 degres attendus » est une actualite, « Meteo pour ce mardi 24 novembre » n'en est pas une
METEO = _rx(r"^m[ée]t[ée]o\b.*\b(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|"
            r"\d{1,2} (janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|"
            r"octobre|novembre|d[ée]cembre))\b")
AGENDA = _rx(r"^agenda\b|^emploi\s*:\s*l'agenda\b|^que faire ce week-end\b|^sorties? du week-end\b")
NECRO = _rx(r"^n[ée]crologie\b|\bavis de d[ée]c[èe]s\b|^carnet du jour\b")
PUBLI = _rx(r"\bcontenu (partenaire|sponsoris[ée])\b|\bpubli-?(reportage|r[ée]dactionnel)\b|"
            r"\bcode promo\b|\bbons? plans?\b|^(sponsoris[ée]|partenariat)\b")
# « Jeux » n'y est pas : chez La Depeche et Midi Libre, cette rubrique publie de vrais
# articles (loterie, passionnes de jeux), retire le 2026-11-28 apres lecture des rejets.
RUBRIQUES = {"téléobs", "programme tv", "programmes tv", "télé", "horoscope", "bons plans",
             "shopping", "partenaire", "publi-information", "nécrologie", "avis de décès"}
ENCODAGE = re.compile(r"Ã[\x80-\xbf]|â€|�")


@dataclass(frozen=True)
class Rule:
    id: str
    nom: str
    test: Callable[[dict, datetime], bool]


def _titre(a: dict) -> str:
    return a.get("titre") or ""


RULES: list[Rule] = [
    Rule("R01_titre_vide", "titre vide", lambda a, now: not _titre(a)),
    Rule("R02_encodage", "encodage casse", lambda a, now: bool(ENCODAGE.search(_titre(a)))),
    Rule("R03_titre_court", "titre sans information",
         lambda a, now: len(_titre(a)) < TITRE_MIN),
    Rule("R04_horoscope", "horoscope", lambda a, now: bool(HOROSCOPE.search(_titre(a)))),
    Rule("R05_jeux", "jeux, concours, tirages", lambda a, now: bool(JEUX.search(_titre(a)))),
    Rule("R06_meteo", "meteo du jour", lambda a, now: bool(METEO.search(_titre(a)))),
    Rule("R07_agenda", "agendas et sorties", lambda a, now: bool(AGENDA.search(_titre(a)))),
    Rule("R08_necrologie", "necrologie (donnee personnelle)",
         lambda a, now: bool(NECRO.search(_titre(a)))),
    Rule("R09_publi", "contenu commercial", lambda a, now: bool(PUBLI.search(_titre(a)))),
    Rule("R10_rubrique", "rubrique hors actualite",
         lambda a, now: (a.get("rubrique") or "").casefold() in RUBRIQUES),
    Rule("R11_date_future", "date dans le futur",
         lambda a, now: a.get("publie_le") is not None and a["publie_le"] > now + FUTUR_TOLERANCE),
    Rule("R12_perime", "publie il y a plus de 48 h",
         lambda a, now: a.get("publie_le") is not None and a["publie_le"] < now - FRAICHEUR),
]
DEDUP_EXACT = "R13_doublon_exact"
DEDUP_PROCHE = "R14_doublon_proche"
ALL_RULE_IDS = [r.id for r in RULES] + [DEDUP_EXACT, DEDUP_PROCHE]


def first_match(article: dict, now: datetime) -> str | None:
    for rule in RULES:
        if rule.test(article, now):
            return rule.id
    return None


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


class Deduplicator:
    """Garde en memoire les titres deja retenus (fenetre glissante) et repere les doublons.

    Exact : meme cle de titre (minuscules, sans accents ni ponctuation).
    Proche : Jaccard sur les mots >= 0,8, pour deux titres d'au moins 5 mots
    (« meme titre a deux mots pres »). Le premier publie est garde, les suivants rejetes
    avec l'identifiant de l'article garde, pour la tracabilite.
    """

    def __init__(self, kept: list[tuple[int, str]] = ()):
        self.exact: dict[str, int] = {}
        self.words: list[tuple[int, set[str]]] = []
        for pid, key in kept:
            self.add(pid, key)

    def add(self, propre_id: int, key: str) -> None:
        self.exact.setdefault(key, propre_id)
        words = set(key.split())
        if len(words) >= MOTS_MIN_JACCARD:
            self.words.append((propre_id, words))

    def match(self, key: str) -> tuple[str, int] | None:
        if key in self.exact:
            return DEDUP_EXACT, self.exact[key]
        words = set(key.split())
        if len(words) < MOTS_MIN_JACCARD:
            return None
        for pid, other in self.words:
            if jaccard(words, other) >= JACCARD_SEUIL:
                return DEDUP_PROCHE, pid
        return None
