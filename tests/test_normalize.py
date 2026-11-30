"""Une fonction de normalisation, un test (TD 4)."""

from datetime import UTC, datetime, timedelta, timezone

from src import normalize as n


def test_strip_html():
    assert n.strip_html("<b>Grève</b> à <a href='x'>Lyon</a>").split() == ["Grève", "à", "Lyon"]


def test_unescape_entities_y_compris_double_encodage():
    assert n.unescape_entities("Pr&eacute;fet &amp;amp; maire") == "Préfet & maire"


def test_repair_mojibake():
    assert n.repair_mojibake("Ã‰lections rÃ©gionales") == "Élections régionales"
    assert n.repair_mojibake("Déjà propre") == "Déjà propre"


def test_normalize_spaces():
    assert n.normalize_spaces("  Un titre \n\t sur  deux lignes ") == "Un titre sur deux lignes"


def test_normalize_punctuation():
    tiret, apostrophe = chr(0x2013), chr(0x2019)
    assert n.normalize_punctuation(f"Paris {tiret} l{apostrophe}hiver") == "Paris - l'hiver"


def test_bound_length_coupe_sur_un_mot():
    text = "mot " * 80
    out = n.bound_length(text, 50)
    assert len(out) <= 50 and out.endswith(n.ELLIPSE) and not out[:-1].endswith(" ")
    assert n.bound_length("court") == "court"


def test_to_utc():
    paris = timezone(timedelta(hours=1))
    attendu = datetime(2026, 11, 28, 7, tzinfo=UTC)
    assert n.to_utc(datetime(2026, 11, 28, 8, tzinfo=paris)) == attendu
    assert n.to_utc(datetime(2026, 11, 28, 8)).tzinfo == UTC
    assert n.to_utc("pas une date") is None and n.to_utc(None) is None


def test_title_key():
    assert n.title_key("Élections : l'État répond !") == "elections l etat repond"


def test_normalize_article_date_absente_estimee_par_la_collecte():
    collecte = datetime(2026, 11, 28, 6, tzinfo=UTC)
    art = n.normalize_article({"titre": " <i>Un titre</i> ", "extrait": None, "publie_le": None,
                               "collecte_le": collecte, "rubrique": " Politique "})
    assert art["titre"] == "Un titre" and art["titre_cle"] == "un titre"
    assert art["publie_le"] == collecte and art["date_estimee"] is True
    assert art["rubrique"] == "Politique" and art["extrait"] == ""
