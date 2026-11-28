"""Sources de secours : URL de secours du meme titre, et sources de secours par departement."""

from pathlib import Path

import httpx

from src import collect

FIXTURE = (Path(__file__).parent / "fixtures" / "sample_feed.xml").read_bytes()


def test_url_de_secours_prend_le_relais(tmp_path):
    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/une.xml":
            return httpx.Response(410)
        return httpx.Response(200, content=FIXTURE)

    source = {"nom": "Titre", "acces": "https://t.example/une.xml",
              "acces_secours": "https://t.example/continu.xml"}
    ctx = collect.Context(tmp_path, "t", conn=None, sleep=lambda s: None)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        entry = collect.process_source(client, ctx, source)
    assert entry["status"] == "ok" and entry["items"] == 2
    assert entry["via_secours"] == "https://t.example/continu.xml"


def test_sans_secours_l_echec_reste_un_echec(tmp_path):
    def handler(request):
        return httpx.Response(404 if request.url.path == "/robots.txt" else 410)

    ctx = collect.Context(tmp_path, "t", conn=None, sleep=lambda s: None)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        entry = collect.process_source(client, ctx, {"nom": "T", "acces": "https://t.example/x"})
    assert entry["status"] == "error" and "via_secours" not in entry


SOURCES = [
    {"nom": "Principale 29", "role": "principale", "departements": "29 56"},
    {"nom": "Principale 75", "role": "principale", "departements": "75"},
    {"nom": "Secours 29", "role": "secours", "departements": "29"},
    {"nom": "Secours 75", "role": "secours", "departements": "75"},
]


def test_secours_inactif_tant_que_tout_va_bien():
    noms = [s["nom"] for s in collect.backups_needed(SOURCES, {})]
    assert noms == ["Principale 29", "Principale 75"]


def test_secours_active_pour_le_departement_dont_la_principale_dort():
    states = {"principale-29": {"actif": False}}
    noms = [s["nom"] for s in collect.backups_needed(SOURCES, states)]
    assert noms == ["Principale 29", "Principale 75", "Secours 29"]
