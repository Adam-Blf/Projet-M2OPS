-- 001 : table des articles bruts (TD 3, V1)
CREATE TABLE IF NOT EXISTS articles_bruts (
    id            BIGSERIAL PRIMARY KEY,
    url_canonique TEXT        NOT NULL UNIQUE,
    lien          TEXT        NOT NULL,
    titre         TEXT        NOT NULL,
    extrait       TEXT        CHECK (char_length(extrait) <= 200),
    publie_le     TIMESTAMPTZ,
    rubrique      TEXT,
    titre_presse  TEXT,
    source_id     TEXT        NOT NULL,
    source        TEXT        NOT NULL,
    type          TEXT,
    region        TEXT,
    collecte_le   TIMESTAMPTZ NOT NULL DEFAULT now(),
    run_id        TEXT        NOT NULL
);
CREATE INDEX IF NOT EXISTS articles_bruts_collecte_le ON articles_bruts (collecte_le);
CREATE INDEX IF NOT EXISTS articles_bruts_source_id ON articles_bruts (source_id);
