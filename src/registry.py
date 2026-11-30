"""Registre des versions du modele de themes (TD 6).

Une version = un jeu de parametres (config/clustering.yaml), identifie par son hash. Statuts :
candidat -> production (promotion) ou recalee ; production -> retiree (remplacee, ou retour
arriere). Une seule version en production, tenu par un index unique de la base. Chaque
changement de statut est journalise dans `registre_evenements`.

    python -m src.registry statut                 # quelle version tourne, et l'historique
    python -m src.registry retour-arriere --par adam --motif "themes absurdes"
    python -m src.registry promouvoir 3 --par adam --motif "relu a la main"
    python -m src.registry relecture <run_id>     # tire 10 articles a relire
    python -m src.registry relecture <run_id> --bien-places 8 --par adam
"""

import argparse
import hashlib
import json
import sys

from src import storage


def config_hash(params: dict) -> str:
    return hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()


def _event(cur, action, version, par_qui, depuis=None, motif=None) -> None:
    cur.execute("INSERT INTO registre_evenements (action, version, depuis, par_qui, motif)"
                " VALUES (%s, %s, %s, %s, %s)", (action, version, depuis, par_qui, motif))


REQUIRED = {"fenetre_heures": int, "embeddings": dict, "hdbscan": dict, "nommage": dict}


def validate(params: dict) -> None:
    """Refuse un jeu de parametres incomplet : il casserait le pipeline une fois promu."""
    for key, typ in REQUIRED.items():
        if not isinstance(params.get(key), typ):
            raise ValueError(f"parametres invalides : `{key}` manquant ou mal forme")
    for key in ("modele", "batch"):
        if key not in params["embeddings"]:
            raise ValueError(f"parametres invalides : `embeddings.{key}` manquant")
    if "min_cluster_size" not in params["hdbscan"]:
        raise ValueError("parametres invalides : `hdbscan.min_cluster_size` manquant")


def register(conn, params: dict, origine: str) -> tuple[int, str]:
    """Inscrit le jeu de parametres s'il est nouveau. Retourne (version, statut)."""
    validate(params)
    h = config_hash(params)
    with conn, conn.cursor() as cur:
        cur.execute("SELECT version, statut FROM versions_modele WHERE config_hash = %s", (h,))
        row = cur.fetchone()
        if row:
            return row
        cur.execute("INSERT INTO versions_modele (config_hash, parametres, origine)"
                    " VALUES (%s, %s, %s) RETURNING version, statut",
                    (h, json.dumps(params), origine))
        version, statut = cur.fetchone()
        _event(cur, "inscription", version, origine)
        return version, statut


def production(conn) -> tuple[int, dict] | None:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT version, parametres FROM versions_modele WHERE statut = 'production'")
        return cur.fetchone()


def promote(conn, version: int, par_qui: str, motif: str, run_id: str | None = None) -> None:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT version FROM versions_modele WHERE statut = 'production'")
        row = cur.fetchone()
        previous = row[0] if row else None
        if previous == version:
            return
        if previous is not None:
            cur.execute("UPDATE versions_modele SET statut = 'retiree' WHERE version = %s",
                        (previous,))
        cur.execute("UPDATE versions_modele SET statut = 'production', promue_le = now(),"
                    " par_qui = %s, run_evaluation = coalesce(%s, run_evaluation)"
                    " WHERE version = %s RETURNING version", (par_qui, run_id, version))
        if cur.fetchone() is None:
            raise ValueError(f"version {version} inconnue")
        _event(cur, "promotion", version, par_qui, previous, motif)


def reject(conn, version: int, par_qui: str, motif: str, run_id: str) -> None:
    with conn, conn.cursor() as cur:
        cur.execute("UPDATE versions_modele SET statut = 'recalee', run_evaluation = %s"
                    " WHERE version = %s AND statut = 'candidat'", (run_id, version))
        if cur.rowcount:
            _event(cur, "recalage", version, par_qui, motif=motif)


def rollback(conn, par_qui: str, motif: str) -> int:
    """Remet en production la version promue juste avant l'actuelle. Retourne la version."""
    with conn, conn.cursor() as cur:
        cur.execute("SELECT version FROM versions_modele WHERE statut = 'production'")
        row = cur.fetchone()
        if not row:
            raise ValueError("aucune version en production")
        current = row[0]
        cur.execute("SELECT depuis FROM registre_evenements WHERE action IN"
                    " ('promotion', 'retour_arriere') AND version = %s AND depuis IS NOT NULL"
                    " ORDER BY quand DESC, id DESC LIMIT 1", (current,))
        prev = cur.fetchone()
        if not prev:
            raise ValueError(f"la version {current} n'a pas de version precedente")
        cur.execute("UPDATE versions_modele SET statut = 'retiree' WHERE version = %s", (current,))
        cur.execute("UPDATE versions_modele SET statut = 'production', promue_le = now(),"
                    " par_qui = %s WHERE version = %s", (par_qui, prev[0]))
        _event(cur, "retour_arriere", prev[0], par_qui, current, motif)
        return prev[0]


def sample(conn, run_id: str, n: int = 10) -> list[tuple]:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT t.nom, p.titre FROM articles_themes a"
                    " JOIN themes t ON t.id = a.theme_id"
                    " JOIN articles_propres p ON p.id = a.propre_id WHERE t.run_id = %s"
                    " ORDER BY md5(p.id::text || %s) LIMIT %s", (run_id, run_id, n))
        return cur.fetchall()


def record_review(conn, run_id: str, n: int, ok: int, par_qui: str, notes: str | None) -> None:
    with conn, conn.cursor() as cur:
        cur.execute("INSERT INTO relectures (run_id, echantillon, bien_places, par_qui, notes)"
                    " VALUES (%s, %s, %s, %s, %s)", (run_id, n, ok, par_qui, notes))


def history(conn, limit: int = 20) -> list[tuple]:
    with conn, conn.cursor() as cur:
        cur.execute("SELECT quand, action, version, depuis, par_qui, motif FROM"
                    " registre_evenements ORDER BY quand DESC, id DESC LIMIT %s", (limit,))
        return cur.fetchall()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Registre des versions du modele de themes")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("statut")
    rb = sub.add_parser("retour-arriere")
    rb.add_argument("--par", required=True)
    rb.add_argument("--motif", required=True)
    pr = sub.add_parser("promouvoir")
    pr.add_argument("version", type=int)
    pr.add_argument("--par", required=True)
    pr.add_argument("--motif", required=True)
    rl = sub.add_parser("relecture")
    rl.add_argument("run_id")
    rl.add_argument("--bien-places", type=int)
    rl.add_argument("--sur", type=int, default=10)
    rl.add_argument("--par")
    rl.add_argument("--notes")
    args = p.parse_args(argv)
    conn = storage.connect()
    try:
        storage.ensure_schema(conn)
        if args.cmd == "retour-arriere":
            print(f"version {rollback(conn, args.par, args.motif)} remise en production")
        elif args.cmd == "promouvoir":
            promote(conn, args.version, args.par, args.motif)
            print(f"version {args.version} en production")
        elif args.cmd == "relecture" and args.bien_places is None:
            for nom, titre in sample(conn, args.run_id, args.sur):
                print(f"[{nom}] {titre}")
        elif args.cmd == "relecture":
            record_review(conn, args.run_id, args.sur, args.bien_places, args.par or "?",
                          args.notes)
            print("relecture enregistree")
        prod = production(conn)
        print(f"en production : version {prod[0]}" if prod else "aucune version en production")
        if args.cmd == "statut":
            for quand, action, v, depuis, par, motif in history(conn):
                print(f"{quand:%Y-%m-%d %H:%M} {action:15} v{v} (depuis v{depuis}) {par}",
                      motif or "")
        return 0
    except ValueError as exc:
        print(f"erreur : {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
