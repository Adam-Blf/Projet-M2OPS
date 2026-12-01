"""Migration d'une base creee par la V1 (incident du 01/12, migration 009).

La production avait une table `sources` au schema de la V1 ; la migration 002, en
CREATE TABLE IF NOT EXISTS, l'a sautee et la collecte est tombee sur `url_flux`.
Ce test rejoue cet etat dans un schema jetable, puis applique toutes les migrations.

Saute si POSTGRES_HOST n'est pas defini, comme tests/test_db.py.
"""

import os
import uuid

import pytest

from src import controls, sources_state, storage
from src.migrate import apply_all

pytestmark = pytest.mark.skipif(not os.environ.get("POSTGRES_HOST"), reason="pas de base")

# schema exact de la table sources en production le 01/12 (V1, branche dev_emilien)
SOURCES_V1 = """
CREATE TABLE sources (
    source_id          TEXT PRIMARY KEY,
    nom                TEXT NOT NULL,
    type               TEXT,
    region             TEXT,
    url                TEXT,
    dernier_passage    TIMESTAMPTZ NOT NULL,
    dernier_run_id     TEXT NOT NULL,
    statut             TEXT NOT NULL,
    http_status        INTEGER,
    duree_ms           INTEGER,
    articles_flux      INTEGER,
    articles_ajoutes   INTEGER,
    erreur             TEXT,
    dernier_succes     TIMESTAMPTZ,
    dernier_article_le TIMESTAMPTZ,
    echecs_consecutifs INTEGER NOT NULL DEFAULT 0
)"""


@pytest.fixture
def base_v1():
    """Une connexion dont le search_path pointe sur un schema jetable a l'etat V1."""
    schema = f"v1_{uuid.uuid4().hex[:10]}"
    conn = storage.connect(retries=3, delay=1)
    with conn, conn.cursor() as cur:
        cur.execute(f"CREATE SCHEMA {schema}")
        cur.execute(f"SET search_path TO {schema}")
        cur.execute(SOURCES_V1)
        cur.execute(
            "INSERT INTO sources (source_id, nom, url, dernier_passage, dernier_run_id, statut,"
            " erreur, dernier_succes) VALUES ('le-monde', 'Le Monde', 'https://ex.test/rss',"
            " now(), 'run-v1', 'ok', NULL, now())"
        )
    yield conn
    conn.rollback()
    with conn, conn.cursor() as cur:
        cur.execute(f"DROP SCHEMA {schema} CASCADE")
    conn.close()


def test_toutes_les_migrations_passent_sur_une_base_v1(base_v1):
    appliquees = apply_all(base_v1)
    assert "009_sources_depuis_v1.sql" in appliquees


def test_la_collecte_inscrit_ses_sources_apres_migration(base_v1):
    apply_all(base_v1)
    sources_state.sync(base_v1, [
        {"nom": "Le Monde", "type": "PQN", "region": "National", "acces": "https://ex.test/rss"},
        {"nom": "Ouest-France", "type": "PQR", "region": "Bretagne",
         "acces": "https://of.test/rss"},
    ])
    etats = sources_state.load(base_v1)
    assert set(etats) >= {"le-monde", "ouest-france"}
    assert etats["le-monde"]["actif"] is True


def test_la_v1_garde_ses_donnees(base_v1):
    apply_all(base_v1)
    with base_v1, base_v1.cursor() as cur:
        cur.execute("SELECT url_flux, derniere_reussite IS NOT NULL, statut FROM sources"
                    " WHERE source_id = 'le-monde'")
        assert cur.fetchone() == ("https://ex.test/rss", True, "ok")


def test_les_controles_lisent_la_colonne_actif(base_v1):
    apply_all(base_v1)
    with base_v1, base_v1.cursor() as cur:
        assert controls._scalar(cur, "SELECT count(*) FROM sources WHERE NOT actif") == 0
