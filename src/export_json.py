"""Livrable du TD 2 : lire une source de sources.csv, la parser, ecrire ses items en JSON.

    python -m src.export_json --source "Le Monde" --out data/items-le-monde.json

Un seul appel HTTP, avec le User-Agent du projet. Le parsing est celui de la collecte
(src/reader.py) : titre, extrait court, lien, date, rubrique, jamais le texte integral.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

from src.reader import load_sources, parse_feed

USER_AGENT = "RevuePresseBot/0.1 (projet etudiant EFREI M2Ops)"


def to_document(source: dict, body: bytes, fetched_at: datetime) -> dict:
    parsed = parse_feed(body)
    return {
        "source": source["nom"],
        "type": source.get("type"),
        "acces": source.get("acces"),
        "recupere_le": fetched_at.isoformat(timespec="seconds"),
        "bozo": parsed["bozo"],
        "items": parsed["articles"],
    }


def write_json(doc: dict, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Lit une source et ecrit ses items en JSON")
    p.add_argument("--source", required=True, help="nom exact dans sources.csv")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    sources = {s["nom"].casefold(): s for s in load_sources()}
    source = sources.get(args.source.casefold())
    if source is None:
        print(f"source inconnue : {args.source}", file=sys.stderr)
        return 1
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=12,
                      follow_redirects=True) as client:
        resp = client.get(source["acces"])
    if resp.status_code != 200:
        print(f"HTTP {resp.status_code}", file=sys.stderr)
        return 2
    doc = to_document(source, resp.content, datetime.now(UTC))
    write_json(doc, args.out)
    print(f"{len(doc['items'])} items ecrits dans {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
