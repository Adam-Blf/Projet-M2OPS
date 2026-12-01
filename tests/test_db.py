"""Tests contre une vraie base PostgreSQL (service de la CI, ou `podman-compose up -d db`).

Sautes si POSTGRES_HOST n'est pas defini : `bin/test` reste utilisable sans base.
"""

import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("POSTGRES_HOST"), reason="pas de base")


@pytest.fixture
def conn():
    from src import storage

    c = storage.connect(retries=3, delay=1)
    storage.ensure_schema(c)
    yield c
    c.close()


def _article(url):
    return {"url_canonique": url, "lien": url, "titre": "Un titre", "extrait": "Un extrait",
            "date": "2026-11-28T06:00:00+00:00", "rubrique": "france", "titre_presse": "Test"}


def test_migrations_idempotentes(conn):
    from src.migrate import apply_all

    assert apply_all(conn) == []  # deja appliquees par la fixture


def test_deux_passages_zero_doublon(conn):
    from src import storage

    src = {"nom": "Test", "type": "PQN", "region": "National"}
    urls = [f"https://test.example/{uuid.uuid4()}" for _ in range(3)]
    first = storage.insert_articles(conn, src, [_article(u) for u in urls], "test", "run-1")
    second = storage.insert_articles(conn, src, [_article(u) for u in urls], "test", "run-2")
    assert (first, second) == (3, 0)


def test_table_sources_tenue_a_jour(conn):
    from src import sources_state

    nom = f"Source {uuid.uuid4().hex[:6]}"
    sources_state.sync(conn, [{"nom": nom, "type": "PQR", "acces": "https://x.example/rss"}])
    sid = sources_state.source_id(nom)
    state, _ = sources_state.apply_outcome({}, ok=False, now_iso="2026-11-28T07:00:00+00:00")
    sources_state.save(conn, sid, state)
    assert sources_state.load(conn)[sid]["echecs_consecutifs"] == 1


def test_nettoyage_de_bout_en_bout(conn, tmp_path, monkeypatch):
    """Bruts -> propres et rejets, tracabilite, rapport du jour, controles, idempotence."""
    from datetime import UTC, datetime, timedelta

    from src import clean, controls, report, storage
    from src.rules import Deduplicator

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    now = datetime.now(UTC)
    tag = uuid.uuid4().hex[:8]
    src = {"nom": "Test", "type": "PQR", "region": "Bretagne"}
    arts = [
        {**_article(f"https://t.example/{tag}/1"), "titre": f"Grève des transports {tag} à Rennes",
         "date": (now - timedelta(hours=1)).isoformat()},
        {**_article(f"https://t.example/{tag}/2"), "titre": f"Grève des transports {tag} à Rennes",
         "date": (now - timedelta(minutes=30)).isoformat()},
        {**_article(f"https://t.example/{tag}/3"), "titre": "Météo pour ce samedi en Bretagne",
         "date": now.isoformat()},
    ]
    storage.insert_articles(conn, src, arts, f"test-{tag}", "run-clean")
    pending = [a for a in clean.fetch_pending(conn) if a["source_id"] == f"test-{tag}"]
    counts = clean.write(conn, clean.decide(pending, Deduplicator(), now), "clean-test")
    assert counts["gardes"] == 1 and counts["R13_doublon_exact"] == 1 and counts["R06_meteo"] == 1

    with conn, conn.cursor() as cur:  # tracabilite : du propre au brut et a sa source
        cur.execute("SELECT b.run_id, b.source FROM articles_propres p JOIN articles_bruts b"
                    " ON b.id = p.brut_id WHERE p.source_id = %s", (f"test-{tag}",))
        assert cur.fetchall() == [("run-clean", "Test")]
        cur.execute("SELECT r.regle, r.doublon_de IS NOT NULL FROM rejets r"
                    " WHERE r.source_id = %s ORDER BY r.regle", (f"test-{tag}",))
        assert cur.fetchall() == [("R06_meteo", False), ("R13_doublon_exact", True)]

    assert [a for a in clean.fetch_pending(conn) if a["source_id"] == f"test-{tag}"] == []
    md, js = report.write_daily(conn, now, tmp_path)
    assert "R06_meteo" in md.read_text(encoding="utf-8") and js.exists()
    assert controls.run(conn, now) == 0
    assert (tmp_path / "metrics" / "qualite.prom").exists()


def _fake_embed(calls):
    """Faux modele : un vecteur par mot-cle connu, pour des themes previsibles."""
    import numpy as np

    vocab = ["greve", "budget", "meteo"]

    def embed(texts):
        calls.append(len(texts))
        out = []
        for t in texts:
            v = np.array([5.0 if w in t.lower() else 0.0 for w in vocab] + [0.1])
            out.append(v + np.random.default_rng(len(t)).normal(0, 0.05, 4))
        return np.array(out, dtype=np.float32)

    return embed


def _propres(conn, tag, titles):
    from datetime import UTC, datetime, timedelta

    from src import clean, storage
    from src.rules import Deduplicator

    now = datetime.now(UTC)
    arts = [{**_article(f"https://t.example/{tag}/{i}"), "titre": f"{t} numero {i} {tag}",
             "date": (now - timedelta(minutes=10 + i)).isoformat()} for i, t in enumerate(titles)]
    storage.insert_articles(conn, {"nom": "Test"}, arts, f"test-{tag}", "run-t5")
    pending = [a for a in clean.fetch_pending(conn) if a["source_id"] == f"test-{tag}"]
    clean.write(conn, clean.decide(pending, Deduplicator(), now), "clean-t5")


def test_embeddings_en_cache_sur_dix_articles(conn):
    from src import embeddings

    tag = uuid.uuid4().hex[:8]
    _propres(conn, tag, ["La grève continue"] * 5 + ["Le budget au Sénat"] * 5)
    with conn, conn.cursor() as cur:
        cur.execute("SELECT id, titre, extrait FROM articles_propres WHERE source_id = %s",
                    (f"test-{tag}",))
        arts = [dict(zip(("id", "titre", "extrait"), r, strict=True)) for r in cur.fetchall()]
    assert len(arts) == 10
    calls = []
    first, n1 = embeddings.vectorize(conn, arts, f"fake-{tag}", _fake_embed(calls))
    second, n2 = embeddings.vectorize(conn, arts, f"fake-{tag}", _fake_embed(calls))
    assert (n1, n2) == (10, 0) and calls == [10]  # le second passage lit le cache
    assert first.shape == (10, 4) and abs(first - second).max() < 1e-6


def test_run_de_themes_trace_et_en_base(conn, tmp_path, monkeypatch):
    import json

    from src import registry, themes_run

    avant = registry.production(conn)

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    tag = uuid.uuid4().hex[:8]
    _propres(conn, tag, ["Greve SNCF les trains arretes"] * 6 + ["Budget vote au Senat"] * 6)
    cfg = themes_run.load_config()
    cfg["embeddings"]["modele"] = f"fake-{tag}"
    permissif = {"seuils": {"silhouette_min": -1, "part_bruit_max": 1, "n_themes_min": 1,
                            "part_plus_gros_theme_max": 1},
                 "derive": {"runs_consecutifs": 2, "silhouette_alerte": -1, "ecart_n_themes": 99}}
    run_id = themes_run.run(conn, cfg, embed=_fake_embed([]), eval_cfg=permissif)
    with conn, conn.cursor() as cur:
        cur.execute("SELECT statut, n_articles, hash_entree, parametres, metriques FROM runs"
                    " WHERE run_id = %s", (run_id,))
        statut, n, h, params, m = cur.fetchone()
        assert statut == "termine" and n >= 12 and len(h) == 64
        assert params["hdbscan"]["min_cluster_size"] == 3 and m["n_themes"] >= 2
        cur.execute("SELECT t.nom, count(*) FROM themes t JOIN articles_themes a"
                    " ON a.theme_id = t.id WHERE t.run_id = %s GROUP BY t.nom", (run_id,))
        assert len(cur.fetchall()) >= 2
    themes = json.loads((tmp_path / "runs" / run_id / "themes.json").read_text())
    assert themes and (tmp_path / "runs" / run_id / "affectations.csv").exists()
    if avant:  # base partagee : rendre la production d'avant le test
        registry.promote(conn, avant[0], "test", "fin du test, production d'avant remise")


def test_registre_promotion_et_retour_arriere_aller_retour(conn):
    import copy

    from src import registry, themes_run

    avant = registry.production(conn)
    tag = uuid.uuid4().hex
    p1, p2 = copy.deepcopy(themes_run.load_config()), copy.deepcopy(themes_run.load_config())
    p1["essai"], p2["essai"] = f"{tag}-1", f"{tag}-2"
    v1, s1 = registry.register(conn, p1, "test")
    v2, _ = registry.register(conn, p2, "test")
    assert s1 == "candidat" and registry.register(conn, p1, "test")[0] == v1
    registry.promote(conn, v1, "test", "premiere version")
    registry.promote(conn, v2, "test", "nouveaux parametres")
    assert registry.production(conn)[0] == v2
    assert registry.rollback(conn, "test", "themes absurdes") == v1  # retour arriere
    assert registry.production(conn)[0] == v1
    registry.promote(conn, v2, "test", "retour a l'actuelle")  # et retour a l'actuelle
    assert registry.production(conn)[0] == v2
    actions = [h[1] for h in registry.history(conn, 4)]
    assert actions[:3] == ["promotion", "retour_arriere", "promotion"]
    if avant:  # la base est partagee : on rend la production d'avant le test
        registry.promote(conn, avant[0], "test", "fin du test, production d'avant remise")


def test_registre_refuse_des_parametres_incomplets(conn):
    import pytest as _pytest

    from src import registry

    with _pytest.raises(ValueError, match="embeddings"):
        registry.register(conn, {"fenetre_heures": 24, "hdbscan": {}, "nommage": {}}, "test")


def test_candidat_recale_ne_touche_pas_aux_themes(conn, tmp_path, monkeypatch):
    from datetime import UTC, datetime

    from src import registry, themes_run

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    tag = uuid.uuid4().hex[:8]
    _propres(conn, tag, ["Greve SNCF les trains arretes"] * 6 + ["Budget vote au Senat"] * 6)
    with conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM themes")
        avant = cur.fetchone()[0]
    cfg = themes_run.load_config()
    cfg["embeddings"]["modele"] = f"fake-{tag}"
    strict = {"seuils": {"silhouette_min": 2, "part_bruit_max": 0, "n_themes_min": 999,
                         "part_plus_gros_theme_max": 0},
              "derive": {"runs_consecutifs": 2, "silhouette_alerte": -1, "ecart_n_themes": 99}}
    version, _ = registry.register(conn, cfg, "test")
    now = datetime.now(UTC)
    articles = themes_run.fetch_window(conn, datetime(2000, 1, 1, tzinfo=UTC), now)
    res = themes_run.run_version(conn, articles, cfg, version, _fake_embed([]), now, strict)
    assert res["verdict"] == "recale"
    with conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM themes")
        assert cur.fetchone()[0] == avant  # les themes du dernier bon run restent seuls
        cur.execute("SELECT statut, verdict, motifs FROM runs WHERE run_id = %s",
                    (res["run_id"],))
        statut, verdict, motifs = cur.fetchone()
        assert (statut, verdict) == ("recale", "recale") and motifs


def test_matin_refuse_sans_toucher_l_url_stable_puis_publie(conn, tmp_path, monkeypatch):
    """Cablage de l'enchainement : une edition refusee n'ecrit rien a l'URL stable, une
    edition valide y est publiee, et chaque cas laisse sa ligne dans `editions`."""
    from datetime import UTC, datetime, timedelta

    from src import edition, matin, themes_run

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(themes_run, "run", lambda *a, **k: None)
    now = datetime.now(UTC)
    ed = {"schema_version": "1.0", "jour": "2000-01-02", "genere_le": now.isoformat(),
          "modele": {"version": None, "run_id": None},
          "couverture": {"articles": 2000, "sources": 150, "sources_pqr": 100, "sources_pqn": 45},
          "themes": [{"rang": 1, "nom": "Theme", "mots_cles": ["a"], "taille": 5,
                      "titres": [{"titre": f"T{i}", "lien": f"https://ex.fr/{i}",
                                  "source": f"S{i}", "type": "PQN",
                                  "publie_le": (now - timedelta(hours=1)).isoformat()}
                                 for i in range(5)]}]}
    vide = {**ed, "themes": []}
    monkeypatch.setattr(edition, "build", lambda *a, **k: vide)
    statut, motifs = matin.run(conn, hors_horaire=True)
    assert statut == "refusee" and any("aucun theme" in m for m in motifs)
    assert not (tmp_path / "editions" / "index.html").exists()

    monkeypatch.setattr(edition, "build", lambda *a, **k: ed)
    statut, motifs = matin.run(conn, hors_horaire=True)
    assert (statut, motifs) == ("publiee", [])
    assert (tmp_path / "editions" / "index.html").exists()
    assert "gazette_edition_publiee 1" in (tmp_path / "metrics" / "edition.prom").read_text()
    with conn, conn.cursor() as cur:
        cur.execute("SELECT statut, publie_le IS NOT NULL FROM editions WHERE jour = '2000-01-02'")
        assert cur.fetchone() == ("publiee", True)


def test_record_collecte_une_ligne_par_passage(conn):
    """TD 8 : chaque passage d'une source ecrit une ligne dans collectes."""
    from pathlib import Path

    from src import collect

    ctx = collect.Context(Path("."), run_id=f"run-{uuid.uuid4()}", conn=conn)
    sid = f"test-{uuid.uuid4()}"
    entry = {"status": "ok", "http_status": 200, "items": 5, "inserted": 2,
             "duration_ms": 123, "via_secours": False, "error": None}
    collect._record_collecte(ctx, sid, entry)
    assert "collecte_error" not in entry

    with conn.cursor() as cur:
        cur.execute("SELECT statut, items, inseres, via_secours FROM collectes"
                    " WHERE run_id = %s AND source_id = %s", (ctx.run_id, sid))
        rows = cur.fetchall()
    assert rows == [("ok", 5, 2, False)]


def test_record_collecte_sans_base_ne_fait_rien(conn):
    """ctx.conn is None (dry-run) : aucune ecriture, aucune erreur."""
    from pathlib import Path

    from src import collect

    ctx = collect.Context(Path("."), run_id="run-dry", conn=None)
    entry = {"status": "error", "http_status": None, "items": 0, "inserted": 0,
             "duration_ms": 0, "via_secours": False, "error": "boom"}
    collect._record_collecte(ctx, "sid", entry)  # ne doit pas lever
    assert "collecte_error" not in entry
