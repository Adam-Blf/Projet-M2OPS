-- 007 : une ligne par source et par passage de collecte (TD 8), pour le tableau de bord
-- (ligne « par source ») et l'alerte « aucune collecte reussie depuis 2 h ».
-- Purgee a 7 jours avec le reste (src/purge.py).
CREATE TABLE IF NOT EXISTS collectes (
    id          BIGSERIAL   PRIMARY KEY,
    run_id      TEXT        NOT NULL,
    source_id   TEXT        NOT NULL,
    statut      TEXT        NOT NULL,     -- ok, not_modified, error, error_endormie, sleeping, skipped_robots
    http_status INTEGER,
    items       INTEGER,
    inseres     INTEGER,
    duree_ms    INTEGER,
    via_secours BOOLEAN     NOT NULL DEFAULT false,
    erreur      TEXT,
    quand       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS collectes_quand ON collectes (quand);
CREATE INDEX IF NOT EXISTS collectes_source_quand ON collectes (source_id, quand DESC);
