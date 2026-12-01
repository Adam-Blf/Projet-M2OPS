"""Edition du matin (TD 7) : chaque controle bloquant refuse une edition fabriquee pour lui."""

import copy
import json
from datetime import UTC, datetime, timedelta

import pytest

from src import edition, publish

CFG = edition.load_config()
NOW = datetime(2026, 11, 29, 5, 50, tzinfo=UTC)  # 6 h 50 a Paris


def titre(i, source="Le Monde", heures=2):
    return {"titre": f"Titre {i}", "lien": f"https://ex.fr/{i}", "source": source, "type": "PQN",
            "publie_le": (NOW - timedelta(hours=heures)).isoformat()}


def bonne_edition():
    themes = [{"rang": r, "nom": f"Theme {r}", "mots_cles": ["a"], "taille": 10,
               "titres": [titre(r * 10 + i, f"Source {i}") for i in range(5)]} for r in (1, 2)]
    return {"schema_version": "1.0", "jour": "2026-11-29", "genere_le": NOW.isoformat(),
            "themes": themes, "modele": {"version": 6, "run_id": "themes-x"},
            "couverture": {"articles": 2000, "sources": 150, "sources_pqr": 100,
                           "sources_pqn": 45}}


def test_une_bonne_edition_passe():
    assert edition.check(bonne_edition(), CFG, NOW) == []


@pytest.mark.parametrize("abimer,attendu", [
    (lambda e: e.update(themes=[]), "aucun theme"),
    (lambda e: e["themes"][0].update(titres=e["themes"][0]["titres"][:2]), "2 titre(s)"),
    (lambda e: e["themes"][0]["titres"].__setitem__(0, titre(99, heures=30)), "plus de 24 h"),
    (lambda e: e["themes"][1]["titres"].__setitem__(0, e["themes"][0]["titres"][0]),
     "en double"),
    (lambda e: e["couverture"].update(articles=50), "50 articles"),
    (lambda e: e["couverture"].update(sources=12), "12 sources"),
    (lambda e: e["couverture"].update(sources_pqr=3), "sources PQR"),
    (lambda e: e["couverture"].update(sources_pqn=2), "sources PQN"),
])
def test_chaque_controle_refuse_l_edition_fabriquee_pour_lui(abimer, attendu):
    ed = bonne_edition()
    abimer(ed)
    motifs = edition.check(ed, CFG, NOW)
    assert any(attendu in m for m in motifs), motifs


def test_generation_apres_7h30_refusee_sauf_essai():
    tard = datetime(2026, 11, 29, 6, 45, tzinfo=UTC)  # 7 h 45 a Paris
    assert any("apres 07:30" in m for m in edition.check(bonne_edition(), CFG, tard))
    assert edition.check(bonne_edition(), CFG, tard, hors_horaire=True) == []


def test_titres_de_sources_differentes_d_abord():
    rows = [{"source": "A", "proximite": 0.9}, {"source": "A", "proximite": 0.8},
            {"source": "B", "proximite": 0.7}, {"source": "C", "proximite": 0.6}]
    assert [r["source"] for r in edition.pick_titles(rows, 3, True)] == ["A", "B", "C"]
    assert [r["source"] for r in edition.pick_titles(rows, 4, True)] == ["A", "B", "C", "A"]


def test_html_echappe_et_liens_surs():
    ed = bonne_edition()
    ed["themes"][0]["titres"][0].update(titre="<script>alert(1)</script>", lien="javascript:x()")
    page = publish.render_html(ed)
    assert "<script>" not in page and "&lt;script&gt;" in page
    assert 'href="javascript' not in page and 'href="#"' in page
    assert "https://" not in page.split("<style>")[1].split("</style>")[0]  # aucun CDN


def test_archive_et_url_stable(tmp_path):
    hier = bonne_edition()
    hier["jour"] = "2026-11-28"
    publish.publish(hier, tmp_path)
    publish.publish(bonne_edition(), tmp_path)
    folder = tmp_path / "editions"
    assert {p.name for p in folder.iterdir()} >= {"2026-11-28.html", "2026-11-29.html",
                                                  "2026-11-29.json", "index.html",
                                                  "edition.json", "archives.html"}
    assert json.loads((folder / "edition.json").read_text(encoding="utf-8"))["jour"] == "2026-11-29"
    assert "2026-11-28.html" in (folder / "archives.html").read_text(encoding="utf-8")


def test_schema_documente_correspond_a_l_edition():
    """Le contrat de sortie (docs/donnees.md) cite chaque cle de premier niveau."""
    from src.reader import PROJECT_ROOT

    doc = (PROJECT_ROOT / "docs" / "donnees.md").read_text(encoding="utf-8")
    for cle in copy.deepcopy(bonne_edition()):
        assert f"`{cle}`" in doc, cle


# ------------------------------------------------------ rubriques et en bref (01/12)
def _histoire(rang, rub, n_sources):
    rows = [{"titre": f"t{rang}-{i}", "lien": f"https://ex.test/{rang}/{i}", "source": f"s{i}",
             "type": "PQR", "publie_le": NOW.isoformat(), "proximite": 1.0 - i / 10}
            for i in range(n_sources)]
    return {"rang": rang, "nom": f"Histoire {rang}", "mots_cles": [], "taille": n_sources,
            "rubrique": rub, "nb_sources": n_sources, "_rows": rows}


def test_split_sections_fait_divers_local_en_bref_affaire_nationale_en_sujet():
    from src.edition import split_sections

    cfg = {"themes_max": 14, "sujets_par_rubrique": 4, "sources_min_sujet": 3,
           "sources_min_rubrique": {"Faits divers": 6}, "en_bref_max": 8}
    histoires = [_histoire(1, "Politique", 12), _histoire(2, "Faits divers", 8),
                 _histoire(3, "Faits divers", 3), _histoire(4, "Sport", 2),
                 _histoire(5, "Faits divers", 1)]
    sujets, bref = split_sections(histoires, cfg)
    assert [t["rang"] for t in sujets] == [1, 2]   # le fait divers national reste un sujet
    assert [t["rang"] for t in bref] == [3]        # le local passe en bref ; 1 source : hors


def test_split_sections_borne_chaque_rubrique():
    from src.edition import split_sections

    cfg = {"themes_max": 14, "sujets_par_rubrique": 2, "sources_min_sujet": 3,
           "sources_min_rubrique": {"Faits divers": 6}, "en_bref_max": 8}
    sujets, _ = split_sections([_histoire(i, "Politique", 5) for i in range(1, 5)], cfg)
    assert len(sujets) == 2


def test_render_html_groupe_par_rubrique_et_echappe_le_bref():
    from src.publish import render_html

    ed = bonne_edition()
    ed["themes"][0]["rubrique"] = "Sport"
    ed["en_bref"] = [{"nom": "<b>Incendie</b> à Beaufort", "titres": [
        {"titre": "x", "lien": "javascript:alert(1)", "source": "Le Dauphiné"}]}]
    page = render_html(ed)
    assert "<h2>Sport</h2>" in page and "<h2>En bref</h2>" in page
    assert 'href="#sport"' in page and 'id="sport"' in page            # sommaire par rubrique
    assert "fonts/anybody.woff2" in page
    assert "https://" not in page.split("<style>")[1].split("</style>")[0]
    assert "&lt;b&gt;Incendie" in page and 'href="#"' in page


def test_publish_pose_les_polices_a_cote_des_pages(tmp_path):
    from src.publish import publish
    publish(bonne_edition(), tmp_path)
    assert (tmp_path / "editions" / "fonts" / "anybody.woff2").stat().st_size > 10_000
    assert (tmp_path / "editions" / "fonts" / "literata.woff2").exists()


def test_un_bref_trop_vieux_bloque_aussi():
    ed = bonne_edition()
    ed["en_bref"] = [{"nom": "Bref", "titres": [titre(77, heures=30)]}]
    assert any("plus de 24 h" in m for m in edition.check(ed, CFG, NOW))
