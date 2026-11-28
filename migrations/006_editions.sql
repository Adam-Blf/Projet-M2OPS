-- 006 : les editions quotidiennes (TD 7). Une ligne par jour, publiee ou refusee.
CREATE TABLE IF NOT EXISTS editions (
    jour            DATE        PRIMARY KEY,           -- jour de l'edition, heure de Paris
    statut          TEXT        NOT NULL CHECK (statut IN ('publiee', 'refusee')),
    motifs          JSONB       NOT NULL DEFAULT '[]', -- controles en echec si refusee
    run_themes      TEXT        REFERENCES runs (run_id) ON DELETE SET NULL,
    version_modele  INTEGER     REFERENCES versions_modele (version),
    schema_version  TEXT        NOT NULL,
    n_themes        INTEGER     NOT NULL,
    n_articles      INTEGER     NOT NULL,
    genere_le       TIMESTAMPTZ NOT NULL,
    publie_le       TIMESTAMPTZ,
    duree_s         REAL,                              -- enchainement complet du matin
    fichier         TEXT
);
