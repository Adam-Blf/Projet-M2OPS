"""Evaluation automatique (TD 6) : seuils, derive, et evaluation de la CI sur l'instantane reel."""

import copy
from pathlib import Path

from src import eval_ci, evaluation, themes_run

CFG = evaluation.load_config()
BON = {"silhouette": 0.33, "part_bruit": 0.65, "n_themes": 83, "part_plus_gros_theme": 0.014}
SNAPSHOT = Path(__file__).parent / "fixtures" / "eval" / "vecteurs-hier.npz"


def test_un_bon_run_passe():
    assert evaluation.verdict(BON, [BON] * 7, CFG) == ("ok", [])


def test_chaque_seuil_recale():
    for champ, valeur in (("silhouette", 0.1), ("part_bruit", 0.9), ("n_themes", 3),
                          ("part_plus_gros_theme", 0.4), ("silhouette", None)):
        v, motifs = evaluation.verdict({**BON, champ: valeur}, [BON] * 7, CFG)
        assert v == "recale" and len(motifs) == 1, champ


def test_derive_silhouette_deux_runs_de_suite():
    faible = {**BON, "silhouette": 0.22}
    assert evaluation.verdict(faible, [BON], CFG)[0] == "ok"  # une fois : pas une derive
    v, motifs = evaluation.verdict(faible, [faible, BON], CFG)
    assert v == "revue" and "silhouette" in motifs[0]


def test_derive_nombre_de_themes():
    peu = {**BON, "n_themes": 30}
    assert evaluation.verdict(peu, [BON] * 7, CFG)[0] == "ok"  # une journee atypique
    assert evaluation.verdict(peu, [peu] + [BON] * 6, CFG)[0] == "revue"


def test_la_configuration_en_service_passe_sur_les_donnees_d_hier():
    verdict, motifs, m = eval_ci.evaluate(SNAPSHOT, themes_run.load_config(), CFG)
    assert verdict == "ok", motifs
    assert m["n_articles"] > 1000


def test_une_mauvaise_configuration_est_recalee_par_la_ci():
    cfg = copy.deepcopy(themes_run.load_config())
    cfg["hdbscan"]["min_cluster_size"] = 300  # presque plus aucun theme
    verdict, motifs, _ = eval_ci.evaluate(SNAPSHOT, cfg, CFG)
    assert verdict == "recale" and motifs


def test_instantane_d_un_autre_modele_refuse():
    cfg = copy.deepcopy(themes_run.load_config())
    cfg["embeddings"]["modele"] = "autre/modele"
    assert eval_ci.evaluate(SNAPSHOT, cfg, CFG)[0] == "recale"
