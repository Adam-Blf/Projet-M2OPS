-- 003 : articles propres et rejets (TD 4)
-- Chaque article brut finit dans exactement une des deux tables (cle brut_id unique).
-- Tracabilite : propre -> brut_id -> articles_bruts (source, run_id, fichier brut du jour).
-- ON DELETE CASCADE : la purge des bruts a J+7 emporte propres et rejets avec eux.
CREATE TABLE IF NOT EXISTS articles_propres (
    id            BIGSERIAL   PRIMARY KEY,
    brut_id       BIGINT      NOT NULL UNIQUE REFERENCES articles_bruts (id) ON DELETE CASCADE,
    url_canonique TEXT        NOT NULL UNIQUE,
    titre         TEXT        NOT NULL CHECK (titre <> ''),
    titre_cle     TEXT        NOT NULL,
    extrait       TEXT        CHECK (char_length(extrait) <= 200),
    publie_le     TIMESTAMPTZ NOT NULL,
    date_estimee  BOOLEAN     NOT NULL DEFAULT false,
    rubrique      TEXT,
    source_id     TEXT        NOT NULL,
    source        TEXT        NOT NULL,
    type          TEXT,
    region        TEXT,
    run_id        TEXT        NOT NULL,
    nettoye_le    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS articles_propres_publie_le ON articles_propres (publie_le);
CREATE INDEX IF NOT EXISTS articles_propres_titre_cle ON articles_propres (titre_cle);

CREATE TABLE IF NOT EXISTS rejets (
    id          BIGSERIAL   PRIMARY KEY,
    brut_id     BIGINT      NOT NULL UNIQUE REFERENCES articles_bruts (id) ON DELETE CASCADE,
    regle       TEXT        NOT NULL,
    doublon_de  BIGINT      REFERENCES articles_propres (id) ON DELETE SET NULL,
    source_id   TEXT        NOT NULL,
    titre       TEXT,
    run_id      TEXT        NOT NULL,
    rejete_le   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS rejets_rejete_le ON rejets (rejete_le);
CREATE INDEX IF NOT EXISTS rejets_regle ON rejets (regle);
