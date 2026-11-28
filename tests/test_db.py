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
