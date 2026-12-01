"""Regroupement, nommage et metriques (TD 5), sur des vecteurs synthetiques, sans modele."""

import numpy as np

from src.themes import NOISE, cluster, metrics, name_clusters, proximity

PARAMS = {"min_cluster_size": 3, "min_samples": 2, "metric": "cosine",
          "cluster_selection_method": "eom"}


def three_topics(seed=0):
    rng = np.random.default_rng(seed)
    centers = np.eye(3, 16) * 10
    x = np.vstack([c + rng.normal(0, 0.3, (6, 16)) for c in centers])
    return np.vstack([x, rng.normal(0, 3, (2, 16))])  # deux articles isoles


def test_cluster_retrouve_les_themes_et_est_reproductible():
    x = three_topics()
    labels = cluster(x, PARAMS)
    assert len(set(labels) - {NOISE}) == 3
    assert len(set(labels[:6])) == 1 and len(set(labels[6:12])) == 1
    assert (cluster(x, PARAMS) == labels).all()  # meme entree, memes themes


def test_trop_peu_d_articles_tout_est_bruit():
    assert (cluster(np.ones((2, 4)), PARAMS) == NOISE).all()


def test_nommage_par_mots_distinctifs():
    texts = ["Grève SNCF : les trains à l'arrêt", "La grève SNCF se durcit",
             "SNCF, une grève reconduite", "Le budget voté au Sénat", "Le Sénat adopte le budget",
             "Budget : le Sénat tranche", "Un fait divers isolé"]
    labels = np.array([0, 0, 0, 1, 1, 1, NOISE])
    names = name_clusters(texts, labels, {"les", "le", "la", "une", "se", "au"}, 3, 2)
    assert set(names[0][1][:2]) == {"grève", "sncf"}  # accents gardes dans le nom
    assert set(names[1][1][:2]) == {"budget", "sénat"}
    assert names[0][0] in ("Grève sncf", "Sncf grève")


def test_metriques():
    x = three_topics()
    m = metrics(x, cluster(x, PARAMS))
    assert m["n_themes"] == 3 and m["n_articles"] == 20 and m["taille_max"] >= 6
    assert 0 <= m["part_bruit"] <= 0.2 and m["silhouette"] > 0.5


def test_proximite_au_centre():
    x = three_topics()
    labels = cluster(x, PARAMS)
    p = proximity(x, labels)
    assert (p[:18] > 0.9).all()  # les articles des trois themes, pres de leur centre
    assert (p[18:] < 0.5).all()  # les deux isoles, rattaches ou non, en restent loin


# ------------------------------------------------- doublons et titres (01/12)
def test_headline_retire_la_rubrique_et_coupe_au_mot():
    from src.themes import headline

    assert headline("Justice. Nicolas Sarkozy condamné en appel") == \
        "Nicolas Sarkozy condamné en appel"
    assert headline("VÉRIF' - Une partie de l'Europe est-elle résistante ?") == \
        "Une partie de l'Europe est-elle résistante ?"
    assert headline("Coupe de France : Strasbourg qualifié") == \
        "Coupe de France : Strasbourg qualifié"
    long = headline("mot " * 60, max_len=30)
    assert long.endswith("…") and len(long) <= 31 and long[0] == "M"


def test_headlines_prend_le_titre_le_plus_central():
    from src.themes import headlines

    vectors = np.array([[1.0, 0.0], [0.9, 0.1], [0.6, 0.4], [0.0, 1.0]])
    labels = np.array([0, 0, 0, -1])
    titres = ["A", "B central", "C", "bruit"]
    assert headlines(titres, vectors, labels) == {0: "B central"}
