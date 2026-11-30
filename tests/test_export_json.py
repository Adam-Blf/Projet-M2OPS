"""Livrable du TD 2 : une source lue, parsee et ecrite en JSON (sans reseau, sur la fixture)."""

import json
from datetime import UTC, datetime
from pathlib import Path

from src.export_json import to_document, write_json

FIXTURE = (Path(__file__).parent / "fixtures" / "sample_feed.xml").read_bytes()


def test_items_ecrits_en_json(tmp_path):
    src = {"nom": "Gazette Test", "type": "PQN", "acces": "https://news.example/rss"}
    doc = to_document(src, FIXTURE, datetime(2026, 11, 28, tzinfo=UTC))
    out = tmp_path / "items.json"
    write_json(doc, out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["source"] == "Gazette Test" and len(data["items"]) == 2
    assert {"titre", "lien", "extrait", "date"} <= set(data["items"][0])
