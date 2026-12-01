"""Des groupes HDBSCAN aux histoires et aux rubriques (src/sujets.py)."""

import numpy as np

from src.sujets import (
    entities,
    merge_stories,
    rubric_centres,
    rubrique,
    rubrique_rss,
    split_by_entities,
    stories_labels,
)


def _unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def test_entities_garde_les_noms_propres_hors_debut_de_phrase():
    e = entities("Procès d'Émilie König : l'ancienne djihadiste condamnée à Paris")
    assert {"émilie", "könig", "paris"} <= e
    assert "procès" not in e


def test_rubrique_rss_ramene_les_libelles_libres_a_huit():
    assert rubrique_rss("Faits-divers - Justice") == "Justice"
    assert rubrique_rss("Accident") == "Faits divers"
    assert rubrique_rss("Election présidentielle 2027") == "Politique"
    assert rubrique_rss("Moyen-Orient") == "International"
    assert rubrique_rss("Football") == "Sport"
    assert rubrique_rss("") is None


def test_un_autre_pays_va_a_l_international_avant_la_politique():
    """Le cas du 01/12 : les legislatives espagnoles etaient rangees en Politique."""
    assert rubrique_rss("Espagne") == "International"
    assert rubrique_rss("Monde - Politique") == "International"
    assert rubrique_rss("Politique") == "Politique"
    assert rubrique_rss("Machine à café") is None      # « chine » seul, pas dans un mot
    assert rubrique_rss("Indemnisation") is None
    assert rubrique_rss("Chine") == "International"
    assert rubrique_rss("Inde") == "International"


def test_un_groupe_d_accidents_sans_lien_est_coupe_en_histoires():
    """Le cas du 01/12 : trois accidents en trois lieux, proches par le genre seulement."""
    titres = ["Un piéton renversé à Die", "Collision mortelle près de Kehl",
              "Accident dans le Tarn : trois blessés"]
    x = _unit([[1, 0.20, 0], [1, 0, 0.20], [1, 0.1, 0.1]])  # cos ~0,98 : meme « genre »
    ents = [entities(t) for t in titres]
    comps = split_by_entities(np.arange(3), x, ents, set(), sim_min=0.55, sim_jumeaux=0.995)
    assert len(comps) == 3


def test_une_meme_affaire_reste_groupee_par_son_nom_propre():
    titres = ["Disparition de Marion Wagon : nouvelles fouilles",
              "Affaire Marion Wagon : un suspect interrogé",
              "Les fouilles reprennent pour Marion Wagon"]
    x = _unit([[1, 0.3, 0], [1, 0, 0.3], [1, 0.2, 0.2]])
    ents = [entities(t) for t in titres]
    assert len(split_by_entities(np.arange(3), x, ents, set(), 0.55, 0.995)) == 1


def test_le_nom_generique_ne_suffit_pas_a_lier():
    titres = ["Grève à Paris ce mardi", "Exposition à Paris ce week-end"]
    x = _unit([[1, 0.4, 0], [1, 0, 0.4]])
    ents = [entities(t) for t in titres]
    assert len(split_by_entities(np.arange(2), x, ents, {"paris"}, 0.55, 0.995)) == 2


def test_deux_moities_d_une_meme_histoire_sont_fusionnees():
    titres = ["Sarkozy condamné en appel", "Sarkozy : la peine confirmée",
              "Riner perd un soutien"]
    x = _unit([[1, 0, 0], [0.98, 0.05, 0], [0, 1, 0]])
    ents = [{"sarkozy"}, {"sarkozy"}, {"riner"}]
    merged = merge_stories([[0], [1], [2]], x, ents, set(), 0.85)
    assert sorted(map(sorted, merged)) == [[0, 1], [2]]
    assert titres  # lisibilite du cas


def test_stories_labels_renumerote_et_met_les_isoles_au_bruit():
    titres = ["Affaire Wagon à Agen", "Wagon : fouilles à Agen", "Un incendie à Beaufort"]
    x = _unit([[1, 0.1, 0], [1, 0, 0.1], [1, 0.05, 0.05]])
    labels = np.array([0, 0, 0])
    out = stories_labels(labels, x, titres, {"sim_jumeaux": 0.9999, "taille_min": 2})
    assert list(out) == [0, 0, -1]


def test_rubrique_vote_puis_centre_le_plus_proche():
    x = _unit([[1, 0], [1, 0.1], [0, 1], [0.1, 1], [0.05, 1]])
    rss = ["Sport", "Sport", "Politique", None, None]
    centres = rubric_centres(x, rss)
    assert rubrique([0, 1], x, rss, centres) == "Sport"          # vote net
    assert rubrique([3, 4], x, rss, centres) == "Politique"      # sans etiquette : centre


def test_une_avance_franche_sans_majorite_l_emporte_sur_le_centre():
    """21 votes International contre 11 Politique sur 74 titres : sous les 40 %, mais net."""
    n = 10
    x = _unit([[0, 1]] * n)                       # centre le plus proche : Politique
    rss = ["International"] * 3 + ["Politique"] * 2 + [None] * 5
    centres = {"Politique": np.array([0.0, 1.0]), "International": np.array([1.0, 0.0])}
    assert rubrique(list(range(n)), x, rss, centres) == "International"
    egal = ["International"] * 3 + ["Politique"] * 3 + [None] * 4
    assert rubrique(list(range(n)), x, egal, centres) == "Politique"  # pas d'avance : centre


def test_un_nom_frequent_dans_une_seule_affaire_n_est_pas_generique():
    from src.sujets import generic_entities

    ents = [{"sarkozy"}] * 40 + [{"paris"}] * 6
    labels = np.array([0] * 40 + [1, 2, 3, 4, 5, 6])
    assert generic_entities(ents, labels, 4) == {"paris"}
