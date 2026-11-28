"""Etat des sources : compteur d'echecs, mise en sommeil a 3 echecs, source en panne reelle."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from src import collect
from src.sources_state import apply_outcome

T = "2026-11-28T07:00:00+00:00"


def test_reussite_remet_le_compteur_a_zero():
    state, asleep = apply_outcome({"echecs_consecutifs": 2}, ok=True, now_iso=T)
    assert state["echecs_consecutifs"] == 0 and state["derniere_reussite"] == T
    assert state["actif"] is True and not asleep


def test_trois_echecs_endorment_la_source_une_seule_fois():
    state = {}
    for n in (1, 2):
        state, asleep = apply_outcome(state, ok=False, now_iso=T, error="HTTP 503")
        assert state["echecs_consecutifs"] == n and state["actif"] and not asleep
    state, asleep = apply_outcome(state, ok=False, now_iso=T, error="HTTP 503")
    assert asleep and state["actif"] is False and state["en_sommeil_depuis"] == T
    state, asleep = apply_outcome(state, ok=False, now_iso=T)
    assert not asleep  # deja endormie : l'alerte ne se repete pas


class _Panne(BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self):  # noqa: N802 (nom impose par http.server)
        if self.path == "/robots.txt":
            self.send_response(404)
        else:
            type(self).hits += 1
            self.send_response(503)
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture
def serveur_en_panne():
    _Panne.hits = 0
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Panne)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/rss"
    httpd.shutdown()


def test_source_en_panne_mise_en_sommeil(tmp_path, serveur_en_panne, monkeypatch):
    """Un vrai serveur HTTP local repond 503 : 3 passages, puis la source n'est plus appelee."""
    monkeypatch.setattr(collect, "RETRIES", 2)
    source = {"nom": "Source En Panne", "type": "PQR", "acces": serveur_en_panne}
    ctx = collect.Context(tmp_path, "test", conn=None, sleep=lambda s: None)
    with httpx.Client(timeout=5) as client:
        statuts = [collect.process_source(client, ctx, source)["status"] for _ in range(4)]

    assert statuts == ["error", "error", "error_endormie", "sleeping"]
    assert _Panne.hits == 3 * 2  # 2 essais par passage (backoff), plus rien une fois endormie
