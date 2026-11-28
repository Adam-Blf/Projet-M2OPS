"""Regles d'exclusion : chaque regle avec un exemple reel ecarte, et ses contre-exemples gardes.

Les titres viennent de la collecte reelle du 2026-11-28 (voir docs/qualite.md).
"""

from datetime import UTC, datetime, timedelta

import pytest

from src.clean import decide
from src.rules import DEDUP_EXACT, DEDUP_PROCHE, Deduplicator, first_match, jaccard

NOW = datetime(2026, 11, 28, 7, tzinfo=UTC)


def art(titre, rubrique=None, publie=NOW - timedelta(hours=2)):
    return {"titre": titre, "rubrique": rubrique, "publie_le": publie}


@pytest.mark.parametrize("titre,regle", [
    ("", "R01_titre_vide"),
    ("Ã‰lections : rÃ©sultats", "R02_encodage"),
    ("1 jour - 1 mot", "R03_titre_court"),
    ("L'horoscope du samedi 28 novembre 2026 : un week-end sous le signe des retrouvailles",
     "R04_horoscope"),
    ("Quiz 100% Gironde ! Jouez et gagnez votre séjour au Futuroscope", "R05_jeux"),
    ("Résultats du Loto du samedi 28 novembre 2026", "R05_jeux"),
    ("Météo pour ce mardi 24 novembre 2026 en Corse", "R06_meteo"),
    ("Météo : un jeudi 26 novembre plutôt ensoleillé", "R06_meteo"),
    ("Emploi : l'agenda du 30 novembre au 7 décembre", "R07_agenda"),
    ("Agenda culturel... des jours qui viennent", "R07_agenda"),
    ("Nécrologie. Céramiste de talent décédé, frère Daniel", "R08_necrologie"),
    ("Contenu partenaire : les meilleurs matelas de l'année", "R09_publi"),
    ("Black Friday : notre sélection de bons plans high-tech", "R09_publi"),
])
def test_regle_ecarte_l_exemple_reel(titre, regle):
    assert first_match(art(titre), NOW) == regle


@pytest.mark.parametrize("titre", [
    # faux positifs releves sur les vraies donnees : ils doivent rester
    "Un inventaire gourmand de la gastronomie du XXIe siècle en 544 pages",
    "Dette publique : S&P laisse la note de la France inchangée",
    "Miss France 2027 : elle va marquer l'histoire du concours",
    "EuroMillions : le gagnant d'un million d'euros ne s'est pas manifesté",
    "Emploi: le dispositif Territoires zéro chômeur de longue durée pérennisé",
    "REPLAY. Présidentielle 2027 : Gérard Larcher va réunir les candidats",
    "EN DIRECT Manifestation du 7 novembre : baisse de la mobilisation",
    "Black Friday. Les agriculteurs organisent des blocages de supermarchés",
    "Kim Jong-un dicte son agenda à Donald Trump",
    "Météo : froid intense dans le Nord, jusqu'à -8°C attendus ce week-end",
    "Météo : le mois de décembre s'annonce très chaud et beaucoup plus arrosé",
])
def test_contre_exemples_gardes(titre):
    assert first_match(art(titre), NOW) is None


def test_rubrique_hors_actualite():
    tele = art("Ce soir, un film culte à ne pas manquer", "TéléObs")
    assert first_match(tele, NOW) == "R10_rubrique"
    assert first_match(art("Ce soir, le Parlement vote le budget", "Politique"), NOW) is None
    loterie = art("Quand la loterie belge sacre, par erreur, des milliers de gagnants", "Jeux")
    assert first_match(loterie, NOW) is None


def test_dates():
    assert first_match(art("Un titre parfaitement normal", publie=NOW + timedelta(hours=3)),
                       NOW) == "R11_date_future"
    assert first_match(art("Un titre parfaitement normal", publie=NOW + timedelta(minutes=30)),
                       NOW) is None  # tolerance d'une heure (horloges des editeurs)
    assert first_match(art("Un titre parfaitement normal", publie=NOW - timedelta(days=3)),
                       NOW) == "R12_perime"


def test_jaccard():
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0 and jaccard(set(), {"a"}) == 0.0


def test_doublons_exact_et_proche():
    d = Deduplicator([(1, "etats unis l armee de l air visee par une cyberattaque")])
    assert d.match("etats unis l armee de l air visee par une cyberattaque") == (DEDUP_EXACT, 1)
    proche = "etats unis l armee de l air visee par une cyberattaque massive"
    assert d.match(proche) == (DEDUP_PROCHE, 1)
    assert d.match("le budget de l armee de l air vote par le senat") is None


def test_titres_courts_jamais_doublons_approches():
    d = Deduplicator([(1, "greve a lyon")])
    assert d.match("greve a paris") is None


def test_decide_dedoublonne_dans_le_lot_et_garde_le_premier():
    lot = [
        {"id": 10, "titre": "Dépêche AFP reprise par huit titres du même groupe", "publie_le": NOW,
         "rubrique": None, "collecte_le": NOW},
        {"id": 11, "titre": "Dépêche AFP reprise par huit titres du même groupe", "publie_le": NOW,
         "rubrique": None, "collecte_le": NOW},
        {"id": 12, "titre": "Météo pour ce samedi en Corse", "publie_le": NOW, "rubrique": None,
         "collecte_le": NOW},
    ]
    out = decide(lot, Deduplicator(), NOW)
    assert [(a["id"], r, d) for a, r, d in out] == [
        (10, None, None), (11, DEDUP_EXACT, -1), (12, "R06_meteo", None)]
