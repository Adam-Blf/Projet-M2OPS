"""Purge des donnees de plus de N jours (7 par defaut, RETENTION_DAYS).

Supprime :
  - les articles de `articles_bruts` collectes il y a plus de N jours ;
  - les dossiers data/raw/AAAA-MM-JJ plus anciens que N jours ;
  - les lignes des journaux data/logs/*.jsonl plus anciennes que N jours ;
  - les rapports de qualite data/rapports/qualite-AAAA-MM-JJ.* de plus de 90 jours
    (REPORT_RETENTION_DAYS) : ils sont petits et servent a comparer les mois entre eux.
Les articles propres et les rejets partent avec leurs articles bruts (ON DELETE CASCADE).

Chaque purge reelle (pas --dry-run, pas --no-db) est tracee dans la table `passages`.
Les tables `sources` et `passages` ne sont pas purgees : elles sont petites
(5 lignes, 2 lignes par jour) et servent a mesurer l'objectif de service.

Exemples :
    python -m src.purge
    python -m src.purge --days 7 --dry-run
"""

import argparse
import json
import os
import re
import shutil
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from src import storage
from src.utils import PARIS, atomic_write_bytes, data_dir, log, now_utc

_DAY_DIR = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_REPORT = re.compile(r"^qualite-(\d{4}-\d{2}-\d{2})\.(md|json)$")
REPORT_RETENTION_DAYS = int(os.environ.get("REPORT_RETENTION_DAYS", "90"))


def purge_raw(root: Path, cutoff: date, dry_run: bool = False) -> list[str]:
    """Supprime data/raw/<jour> pour tout jour strictement anterieur a `cutoff`."""
    raw = root / "raw"
    removed = []
    if not raw.is_dir():
        return removed
    for d in sorted(raw.iterdir()):
        if not (d.is_dir() and _DAY_DIR.match(d.name)):
            continue  # on ne touche qu'aux dossiers dates
        if date.fromisoformat(d.name) < cutoff:
            if not dry_run:
                shutil.rmtree(d)
            removed.append(d.name)
    return removed


def purge_reports(root: Path, cutoff: date, dry_run: bool = False) -> list[str]:
    """Supprime les rapports de qualite dont la date est strictement anterieure a `cutoff`."""
    folder = root / "rapports"
    removed = []
    if not folder.is_dir():
        return removed
    for f in sorted(folder.iterdir()):
        m = _REPORT.match(f.name)
        if m and date.fromisoformat(m.group(1)) < cutoff:
            if not dry_run:
                f.unlink()
            removed.append(f.name)
    return removed


def purge_jsonl(path: Path, cutoff: datetime, dry_run: bool = False) -> int:
    """Retire les lignes dont `ts` est anterieur a `cutoff` ; reecriture atomique."""
    if not path.exists():
        return 0
    kept, dropped = [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            ts = datetime.fromisoformat(json.loads(line)["ts"])
        except (ValueError, KeyError, TypeError):
            kept.append(line)  # ligne illisible : on la garde plutot que la perdre
            continue
        if ts < cutoff:
            dropped += 1
        else:
            kept.append(line)
    if dropped and not dry_run:
        atomic_write_bytes(path, ("\n".join(kept) + "\n" if kept else "").encode())
    return dropped


def _fermer(conn, passage_id, statut: str, t0: float, **valeurs) -> None:
    """Ferme le passage (s'il a ete ouvert) puis la connexion, sans jamais lever."""
    if conn is None:
        return
    try:
        if passage_id is not None:
            try:
                conn.rollback()  # au cas ou une requete precedente a echoue
            except Exception:
                pass
            storage.finish_passage(
                conn, passage_id, statut, now_utc(), round(time.monotonic() - t0, 1), **valeurs
            )
    except Exception as exc:
        log("purge_error", error=f"passage non enregistre : {exc}".strip())
    finally:
        try:
            conn.close()
        except Exception:
            pass


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Purge des donnees anciennes")
    p.add_argument("--days", type=int, default=int(os.environ.get("RETENTION_DAYS", "7")))
    p.add_argument("--dry-run", action="store_true", help="compter sans supprimer")
    p.add_argument("--no-db", action="store_true", help="ne purger que les fichiers")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.days < 1:
        log("purge_error", error="--days doit valoir au moins 1")
        return 1
    root = data_dir()
    now = now_utc()
    cutoff_dt = now - timedelta(days=args.days)
    cutoff_day = now.astimezone(PARIS).date() - timedelta(days=args.days)

    run_id = now.strftime("%Y%m%dT%H%M%SZ")
    t0 = time.monotonic()
    conn = None
    passage_id = None
    articles = None
    if not args.no_db:
        try:
            conn = storage.connect()
            storage.ensure_schema(conn)
            if not args.dry_run:
                passage_id = storage.start_passage(conn, run_id, "purge", now)
            articles = storage.purge_articles(conn, args.days, dry_run=args.dry_run)
        except Exception as exc:
            log("purge_error", error=f"base : {exc}".strip())
            _fermer(conn, passage_id, "echec", t0, erreur=f"base : {exc}".strip())
            return 1

    try:
        raw_days = purge_raw(root, cutoff_day, args.dry_run)
        reports = purge_reports(
            root, now.astimezone(PARIS).date() - timedelta(days=REPORT_RETENTION_DAYS), args.dry_run
        )
        log_lines = {
            p.name: purge_jsonl(p, cutoff_dt, args.dry_run)
            for p in sorted((root / "logs").glob("*.jsonl"))
        }
    except OSError as exc:
        log("purge_error", error=str(exc))
        _fermer(conn, passage_id, "echec", t0, articles_supprimes=articles, erreur=str(exc))
        return 1

    _fermer(
        conn,
        passage_id,
        "ok",
        t0,
        articles_supprimes=articles,
        details={"jours": args.days, "dossiers_bruts": raw_days, "lignes_journal": log_lines},
    )
    log(
        "purge_end",
        days=args.days,
        dry_run=args.dry_run,
        articles_supprimes=articles,
        dossiers_bruts_supprimes=raw_days,
        rapports_supprimes=reports,
        lignes_journal_supprimees=log_lines,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
