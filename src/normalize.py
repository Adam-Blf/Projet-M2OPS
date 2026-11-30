"""Normalisation des articles (TD 4) : une fonction pure par transformation.

Chaque fonction prend une valeur et en rend une autre, sans base ni reseau, et a son test.
`normalize_article` les enchaine dans l'ordre sur un article brut.
"""

import html
import re
import unicodedata
from datetime import UTC, datetime

EXTRAIT_MAX = 200
ELLIPSE = chr(0x2026)
_TAG = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"\s+")
_MOJIBAKE = re.compile(r"Ã[\x80-\xbf]|â€|Â[\xa0-\xbf]")
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
# separateurs typographiques (codes Unicode des tirets et apostrophes courbes)
# ramenes a un tiret ou une apostrophe simples
_DASHES = dict.fromkeys([0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2015, 0x2212], "-")
_QUOTES = dict.fromkeys([0x2018, 0x2019, 0x201A, 0x201B, 0x2032], "'")


def strip_html(text: str) -> str:
    """Retire les balises HTML (un titre de flux en contient parfois)."""
    return _TAG.sub(" ", text or "")


def unescape_entities(text: str) -> str:
    """&amp; -> &, &#233; -> e accent ; deux passes pour les entites doublement encodees."""
    return html.unescape(html.unescape(text or ""))


def repair_mojibake(text: str) -> str:
    """Repare le UTF-8 lu comme du Latin-1 (« Ã© » au lieu de « e accent »), si c'est sur."""
    if not _MOJIBAKE.search(text or ""):
        return text or ""
    try:
        return text.encode("cp1252").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def normalize_spaces(text: str) -> str:
    """Espaces insecables, tabulations, retours a la ligne -> une espace ; bords nettoyes."""
    return _SPACES.sub(" ", unicodedata.normalize("NFC", text or "")).strip()


def normalize_punctuation(text: str) -> str:
    """Tirets et apostrophes typographiques ramenes a leur forme simple."""
    return (text or "").translate(_DASHES).translate(_QUOTES)


def bound_length(text: str, max_len: int = EXTRAIT_MAX) -> str:
    """Coupe a `max_len` caracteres, sur une fin de mot, avec une ellipse."""
    text = text or ""
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return cut + ELLIPSE


def to_utc(value) -> datetime | None:
    """Date en UTC ; une date sans fuseau est supposee deja en UTC."""
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def title_key(title: str) -> str:
    """Cle de comparaison : minuscules, sans accents ni ponctuation, mots separes d'une espace."""
    folded = unicodedata.normalize("NFKD", (title or "").casefold())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return " ".join(_WORD.findall(folded))


def clean_text(text: str) -> str:
    """Chaine complete pour un titre ou un extrait."""
    text = unescape_entities(strip_html(text))
    return normalize_spaces(normalize_punctuation(repair_mojibake(text)))


def normalize_article(raw: dict) -> dict:
    """Article brut (ligne d'articles_bruts) -> article normalise, pret pour les regles."""
    titre = clean_text(raw.get("titre"))
    publie = to_utc(raw.get("publie_le"))
    return {
        **raw,
        "titre": titre,
        "titre_cle": title_key(titre),
        "extrait": bound_length(clean_text(raw.get("extrait"))),
        "rubrique": normalize_spaces(raw.get("rubrique") or "") or None,
        "publie_le": publie or to_utc(raw.get("collecte_le")),
        "date_estimee": publie is None,
    }
