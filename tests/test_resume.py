"""Resume extractif d'un sujet (src/resume.py)."""

from src.resume import nettoie, portee, resume


def row(texte, source, prox, typ="PQN"):
    return {"extrait": texte, "source": source, "proximite": prox, "type": typ}


def test_nettoie_retire_la_queue_et_coupe_a_la_phrase():
    assert nettoie("Le tribunal a rendu sa décision ce lundi soir. Lire la suite") == \
        "Le tribunal a rendu sa décision ce lundi soir."
    assert nettoie("Une phrase complète et assez longue pour compter ici. Une autre coupée [...]") \
        == "Une phrase complète et assez longue pour compter ici."


def test_resume_un_extrait_par_media_du_plus_central_sans_redite():
    rows = [
        row("Nicolas Sarkozy a été condamné à cinq ans de prison ferme en appel lundi.", "A", 0.9),
        row("Nicolas Sarkozy a été condamné à cinq ans de prison ferme en appel ce lundi.", "B",
            0.8),
        row("Son avocat annonce un pourvoi en cassation devant la Cour dès cette semaine.", "C",
            0.7),
        row("Un autre extrait du média A, qui ne doit pas revenir une seconde fois ici.", "A", 0.6),
    ]
    out = resume(rows, "Sarkozy condamné")
    assert [p["source"] for p in out] == ["A", "C"]


def test_resume_ignore_les_extraits_trop_courts_ou_vides():
    assert resume([row("Court.", "A", 1.0), row(None, "B", 0.9)], "Titre") == []


def test_portee_compte_les_medias_une_fois():
    rows = [row("x", "A", 1, "PQR"), row("y", "A", 1, "PQR"), row("z", "B", 1, "PQN")]
    assert portee(rows) == {"medias": 2, "pqr": 1, "pqn": 1}


def test_nettoie_ne_coupe_jamais_un_mot():
    assert nettoie("La cour d'appel a exclu tout mandat de dépôt dans le dossier du financeme") \
        == "La cour d'appel a exclu tout mandat de dépôt dans le dossier du…"
