-- 008 : une ligne par passage de collecte ou de purge (historique des runs, objectif de service).
-- statut : en_cours a l'ouverture, puis ok, partiel ou echec. Petite table, jamais purgee.
CREATE TABLE IF NOT EXISTS passages (
    id                 BIGSERIAL   PRIMARY KEY,
    run_id             TEXT        NOT NULL,
    tache              TEXT        NOT NULL CHECK (tache IN ('collecte', 'purge')),
    debut              TIMESTAMPTZ NOT NULL,
    fin                TIMESTAMPTZ,
    statut             TEXT        NOT NULL CHECK (statut IN ('en_cours', 'ok', 'partiel', 'echec')),
    sources_total      INTEGER,
    sources_ok         INTEGER,
    sources_erreur     INTEGER,
    articles_ajoutes   INTEGER,
    articles_supprimes INTEGER,
    duree_s            REAL,
    details            JSONB,
    erreur             TEXT
);
CREATE INDEX IF NOT EXISTS passages_tache_debut ON passages (tache, debut);
