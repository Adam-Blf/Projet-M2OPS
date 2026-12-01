"""Table `passages` (une ligne par collecte ou purge) sur une vraie base PostgreSQL.

Sautes si POSTGRES_HOST n'est pas defini, comme tests/test_db.py.
"""

import os
import uuid

import pytest

from src import collect, purge, storage

pytestmark = pytest.mark.skipif(not os.environ.get("POSTGRES_HOST"), reason="pas de base")


@pytest.fixture
def conn():
    c = storage.connect(retries=3, delay=1)
    storage.ensure_schema(c)
    yield c
    c.close()


def test_passage_ouvert_puis_ferme(conn):
    run_id = f"run-{uuid.uuid4()}"
    pid = storage.start_passage(conn, run_id, "collecte", collect.now_utc(), 5)
    with conn, conn.cursor() as cur:
        cur.execute("SELECT statut, fin FROM passages WHERE id = %s", (pid,))
        assert cur.fetchone() == ("en_cours", None)

    storage.finish_passage(conn, pid, "partiel", collect.now_utc(), 2.5, sources_ok=4,
                           sources_erreur=1, articles_ajoutes=120,
                           details={"statuts": {"ok": 4, "error": 1}})
    with conn, conn.cursor() as cur:
        cur.execute("SELECT tache, statut, sources_total, sources_ok, sources_erreur,"
                    " articles_ajoutes, details->'statuts'->>'error', fin IS NOT NULL"
                    " FROM passages WHERE id = %s", (pid,))
        assert cur.fetchone() == ("collecte", "partiel", 5, 4, 1, 120, "1", True)


def _nb_purges(conn) -> int:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM passages WHERE tache = 'purge'")
        return cur.fetchone()[0]


def test_purge_trace_son_passage(conn, monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    avant = _nb_purges(conn)
    assert purge.main([]) == 0
    assert _nb_purges(conn) == avant + 1
    with conn, conn.cursor() as cur:
        cur.execute("SELECT statut, details->>'jours', fin IS NOT NULL FROM passages"
                    " WHERE tache = 'purge' ORDER BY id DESC LIMIT 1")
        assert cur.fetchone() == ("ok", "7", True)


def test_purge_dry_run_ne_trace_rien(conn, monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    avant = _nb_purges(conn)
    assert purge.main(["--dry-run"]) == 0
    assert _nb_purges(conn) == avant
