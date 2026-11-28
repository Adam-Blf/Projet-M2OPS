"""Verifie chaque flux de sources.csv (principal et secours) : HTTP, robots.txt, items.

Une requete par flux, 4 en parallele au plus, jamais deux sur le meme flux. A relancer
avant de modifier sources.csv, ou quand une source s'endort.

    python scripts/verifier_sources.py              # tout le fichier
    python scripts/verifier_sources.py --ko         # seulement ce qui ne va pas
"""

import argparse
import concurrent.futures as cf
import sys
import tempfile
from pathlib import Path

import feedparser
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.collect import USER_AGENT, Context, robots_allowed  # noqa: E402
from src.reader import load_sources  # noqa: E402


def check(url: str) -> tuple[str, str, int]:
    ctx = Context(Path(tempfile.mkdtemp(prefix="verif-")), "verif")  # cache robots jetable
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=12, follow_redirects=True) as c:
        try:
            resp = c.get(url)
        except httpx.HTTPError as exc:
            return url, type(exc).__name__, 0
        items = len(feedparser.parse(resp.content).entries)
        if resp.status_code != 200 or not items:
            return url, f"HTTP {resp.status_code}", items
        try:
            allowed = robots_allowed(c, ctx, url)
        except Exception as exc:  # robots.txt injoignable
            return url, f"robots ? {type(exc).__name__}", items
        return url, "ok" if allowed else "robots interdit", items


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--ko", action="store_true", help="n'afficher que les flux en echec")
    args = p.parse_args(argv)
    sources = load_sources()
    urls = [(s["nom"], u) for s in sources for u in (s["acces"], s.get("acces_secours")) if u]
    bad = 0
    with cf.ThreadPoolExecutor(4) as ex:
        for (nom, _), (url, status, items) in zip(urls, ex.map(check, [u for _, u in urls]),
                                                  strict=True):
            bad += status != "ok"
            if status != "ok" or not args.ko:
                print(f"{status:18} {items:4}  {nom:40} {url}")
    print(f"{len(urls)} flux, {bad} en echec", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
