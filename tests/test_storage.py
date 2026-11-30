"""Tests des tables `sources` et `passages` sur une vraie base PostgreSQL.

Ils ne tournent que si TEST_DATABASE_URL est defini, par exemple :
    TEST_DATABASE_URL=postgresql://m2ops:m2ops@localhost:5432/m2ops_test pytest
ATTENTION : les tables du projet sont SUPPRIMEES puis recreees dans cette base.
Ne jamais pointer vers la base de production. En CI, une base jetable est fournie.
"""

import os
from pathlib import Path

import httpx
import psycopg2
import pytest
from psycopg2.extensions import parse_dsn

from src import collect, purge, storage

DSN = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL non defini")

FIXTURE = (Path(__file__).parent / "fixtures" / "sample_feed.xml").read_bytes()
SOURCE = {
    "nom": "Gazette Test",
    "type": "PQN",
    "region": "National",
    "acces": "https://news.example/rss",
}


@pytest.fixture
def conn():
    c = psycopg2.connect(DSN)
    with c, c.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS articles_bruts, sources, passages")
    storage.ensure_schema(c)
    yield c
    c.close()


@pytest.fixture
def pg_env(monkeypatch, tmp_path):
    """Variables lues par storage.connect() et data_dir(), pour lancer les main()."""
    p = parse_dsn(DSN)
    monkeypatch.setenv("POSTGRES_HOST", p.get("host", "localhost"))
    monkeypatch.setenv("POSTGRES_PORT", p.get("port", "5432"))
    monkeypatch.setenv("POSTGRES_DB", p["dbname"])
    monkeypatch.setenv("POSTGRES_USER", p.get("user", ""))
    monkeypatch.setenv("POSTGRES_PASSWORD", p.get("password", ""))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))


def ligne_source(conn, sid="gazette-test"):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT statut, http_status, articles_flux, articles_ajoutes, erreur,"
            " dernier_succes, dernier_article_le, echecs_consecutifs"
            " FROM sources WHERE source_id = %s",
            (sid,),
        )
        cols = [d[0] for d in cur.description]
        row = cur.fetchone()
    conn.rollback()
    return dict(zip(cols, row, strict=True)) if row else None


def passer(conn, tmp_path, handler, run_id="run-1"):
    ctx = collect.Context(tmp_path, run_id, conn=conn, sleep=lambda s: None)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    with client:
        return collect.process_source(client, ctx, SOURCE)


def flux_ok(request):
    if request.url.path == "/robots.txt":
        return httpx.Response(200, text="User-agent: *\nAllow: /\n")
    if request.headers.get("If-None-Match") == '"v1"':
        return httpx.Response(304)
    return httpx.Response(200, content=FIXTURE, headers={"ETag": '"v1"'})


def flux_en_panne(request):
    if request.url.path == "/robots.txt":
        return httpx.Response(200, text="User-agent: *\nAllow: /\n")
    return httpx.Response(500)


# ------------------------------------------------------------------ sources
def test_source_ok_cree_sa_ligne(conn, tmp_path):
    entry = passer(conn, tmp_path, flux_ok)
    assert entry["status"] == "ok" and "db_error" not in entry

    s = ligne_source(conn)
    assert s["statut"] == "ok" and s["http_status"] == 200
    assert s["articles_flux"] == 2 and s["articles_ajoutes"] == 2
    assert s["dernier_succes"] is not None and s["dernier_article_le"] is not None
    assert s["echecs_consecutifs"] == 0 and s["erreur"] is None


def test_source_304_reste_un_succes(conn, tmp_path):
    passer(conn, tmp_path, flux_ok, "run-1")
    premier = ligne_source(conn)
    passer(conn, tmp_path, flux_ok, "run-2")  # meme ETag -> 304

    s = ligne_source(conn)
    assert s["statut"] == "not_modified" and s["http_status"] == 304
    assert s["dernier_succes"] >= premier["dernier_succes"]
    # pas de nouveau flux lu : la date du dernier article est gardee
    assert s["dernier_article_le"] == premier["dernier_article_le"]
    assert s["echecs_consecutifs"] == 0


def test_echecs_consecutifs_puis_retour_a_la_normale(conn, tmp_path):
    passer(conn, tmp_path, flux_ok, "run-1")
    succes = ligne_source(conn)["dernier_succes"]

    passer(conn, tmp_path, flux_en_panne, "run-2")
    passer(conn, tmp_path, flux_en_panne, "run-3")
    s = ligne_source(conn)
    assert s["statut"] == "error" and s["erreur"] == "HTTP 500"
    assert s["echecs_consecutifs"] == 2
    assert s["dernier_succes"] == succes  # le dernier succes n'est pas efface

    (tmp_path / "state" / "gazette-test.json").unlink()  # forcer un 200
    passer(conn, tmp_path, flux_ok, "run-4")
    s = ligne_source(conn)
    assert s["statut"] == "ok" and s["echecs_consecutifs"] == 0 and s["erreur"] is None


def test_une_seule_ligne_par_source(conn, tmp_path):
    for i in range(3):
        passer(conn, tmp_path, flux_ok, f"run-{i}")
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM sources")
        assert cur.fetchone()[0] == 1
    conn.rollback()


# ------------------------------------------------------------------ passages
def test_passage_ouvert_puis_ferme(conn):
    debut = collect.now_utc()
    pid = storage.start_passage(conn, "run-x", "collecte", debut, 5)
    with conn.cursor() as cur:
        cur.execute("SELECT statut, fin FROM passages WHERE id = %s", (pid,))
        assert cur.fetchone() == ("en_cours", None)
    conn.rollback()

    storage.finish_passage(
        conn,
        pid,
        "partiel",
        collect.now_utc(),
        2.5,
        sources_ok=4,
        sources_erreur=1,
        articles_ajoutes=120,
        details={"statuts": {"ok": 4, "error": 1}},
    )
    with conn.cursor() as cur:
        cur.execute(
            "SELECT tache, statut, sources_total, sources_ok, sources_erreur,"
            " articles_ajoutes, details->'statuts'->>'error', fin IS NOT NULL"
            " FROM passages WHERE id = %s",
            (pid,),
        )
        assert cur.fetchone() == ("collecte", "partiel", 5, 4, 1, 120, "1", True)
    conn.rollback()


def test_purge_trace_son_passage(conn, pg_env):
    assert purge.main([]) == 0
    with conn.cursor() as cur:
        cur.execute(
            "SELECT tache, statut, articles_supprimes, details->>'jours', fin IS NOT NULL"
            " FROM passages"
        )
        assert cur.fetchall() == [("purge", "ok", 0, "7", True)]
    conn.rollback()


def test_purge_dry_run_ne_trace_rien(conn, pg_env):
    assert purge.main(["--dry-run"]) == 0
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM passages")
        assert cur.fetchone()[0] == 0
    conn.rollback()
