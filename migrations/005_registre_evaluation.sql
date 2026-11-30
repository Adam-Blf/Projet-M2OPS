-- 005 : registre des versions du modele, verdicts d'evaluation, relectures humaines (TD 6)
-- « Quelle version tourne ce matin, avec quels parametres ? » :
--   SELECT * FROM versions_modele WHERE statut = 'production';
CREATE TABLE IF NOT EXISTS versions_modele (
    version        SERIAL      PRIMARY KEY,
    config_hash    TEXT        NOT NULL UNIQUE,         -- sha256 de config/clustering.yaml
    parametres     JSONB       NOT NULL,
    statut         TEXT        NOT NULL DEFAULT 'candidat'
                   CHECK (statut IN ('candidat', 'production', 'retiree', 'recalee')),
    origine        TEXT        NOT NULL,                -- version du code qui l'a apportee
    cree_le        TIMESTAMPTZ NOT NULL DEFAULT now(),
    promue_le      TIMESTAMPTZ,
    par_qui        TEXT,
    run_evaluation TEXT        REFERENCES runs (run_id) ON DELETE SET NULL
);
-- une seule version en production, tenu par la base
CREATE UNIQUE INDEX IF NOT EXISTS versions_modele_une_production
    ON versions_modele ((true)) WHERE statut = 'production';

-- journal des changements de statut : promotion, retour arriere, recalage
CREATE TABLE IF NOT EXISTS registre_evenements (
    id        BIGSERIAL   PRIMARY KEY,
    quand     TIMESTAMPTZ NOT NULL DEFAULT now(),
    action    TEXT        NOT NULL,                     -- inscription, promotion, retour_arriere, recalage
    version   INTEGER     NOT NULL REFERENCES versions_modele (version),
    depuis    INTEGER     REFERENCES versions_modele (version),
    par_qui   TEXT        NOT NULL,
    motif     TEXT
);

-- verdict de l'evaluation sur chaque run : ok, recale, revue
ALTER TABLE runs ADD COLUMN IF NOT EXISTS version_modele INTEGER REFERENCES versions_modele (version);
ALTER TABLE runs ADD COLUMN IF NOT EXISTS verdict TEXT;
ALTER TABLE runs ADD COLUMN IF NOT EXISTS motifs JSONB NOT NULL DEFAULT '[]';

-- relecture humaine d'un echantillon de dix articles d'un run
CREATE TABLE IF NOT EXISTS relectures (
    id           BIGSERIAL   PRIMARY KEY,
    run_id       TEXT        NOT NULL REFERENCES runs (run_id) ON DELETE CASCADE,
    echantillon  INTEGER     NOT NULL CHECK (echantillon > 0),
    bien_places  INTEGER     NOT NULL CHECK (bien_places >= 0 AND bien_places <= echantillon),
    par_qui      TEXT        NOT NULL,
    notes        TEXT,
    quand        TIMESTAMPTZ NOT NULL DEFAULT now()
);
