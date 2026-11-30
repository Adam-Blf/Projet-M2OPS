"""Controles de qualite : metriques, alerte une seule fois, vrai webhook local."""

import json
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from src.controls import Check, alert, newly_red, to_prometheus

NOW = datetime(2026, 11, 28, 7, tzinfo=UTC)
CHECKS = [Check("aucune_date_future", True, 0, ""), Check("fraicheur_moins_de_2h", False, 5.2, "")]


def test_metriques_prometheus():
    text = to_prometheus(CHECKS, NOW)
    assert 'gazette_qualite_controle_ok{controle="aucune_date_future"} 1' in text
    assert 'gazette_qualite_controle_ok{controle="fraicheur_moins_de_2h"} 0' in text
    assert 'gazette_qualite_controle_valeur{controle="fraicheur_moins_de_2h"} 5.2' in text


def test_alerte_une_seule_fois_par_passage_au_rouge():
    assert [c.id for c in newly_red(CHECKS, {})] == ["fraicheur_moins_de_2h"]
    assert newly_red(CHECKS, {"fraicheur_moins_de_2h": False}) == []  # deja rouge : silence
    assert [c.id for c in newly_red(CHECKS, {"fraicheur_moins_de_2h": True})] == [
        "fraicheur_moins_de_2h"]


class _Webhook(BaseHTTPRequestHandler):
    received: list = []

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers["Content-Length"]))
        type(self).received.append(json.loads(body))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def test_alerte_postee_sur_un_vrai_webhook():
    _Webhook.received = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Webhook)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        ok = alert("controle rouge", f"http://127.0.0.1:{httpd.server_address[1]}/hook")
    finally:
        httpd.shutdown()
    assert ok and _Webhook.received == [{"content": "controle rouge", "text": "controle rouge"}]


def test_alerte_sans_canal_ne_leve_pas():
    assert alert("rien", "") is False
