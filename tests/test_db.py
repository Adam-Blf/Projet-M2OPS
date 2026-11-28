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
