-- 002 : etat de chaque source (TD 3)
-- Une ligne par titre de sources.csv. Le collecteur la tient a jour a chaque passage :
-- derniere reussite, echecs consecutifs, en-tetes conditionnels, mise en sommeil.
CREATE TABLE IF NOT EXISTS sources (
    source_id           TEXT        PRIMARY KEY,
    nom                 TEXT        NOT NULL UNIQUE,
    type                TEXT,
    region              TEXT,
    url_flux            TEXT        NOT NULL,
    actif               BOOLEAN     NOT NULL DEFAULT true,
    derniere_reussite   TIMESTAMPTZ,
    echecs_consecutifs  INTEGER     NOT NULL DEFAULT 0 CHECK (echecs_consecutifs >= 0),
    derniere_erreur     TEXT,
    en_sommeil_depuis   TIMESTAMPTZ,
    etag                TEXT,
    last_modified       TEXT,
    mis_a_jour_le       TIMESTAMPTZ NOT NULL DEFAULT now()
);
