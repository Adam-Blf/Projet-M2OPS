-- 004 : regroupement par themes (TD 5)
-- runs : chaque execution d'une etape ML, avec ses donnees, parametres, metriques, artefacts.
-- embeddings : cache des vecteurs (un par article propre et par modele), jamais recalcules.
-- themes / articles_themes : les themes du jour, rattaches au run qui les a produits.
CREATE TABLE IF NOT EXISTS runs (
    run_id          TEXT        PRIMARY KEY,
    etape           TEXT        NOT NULL,              -- 'themes' (TD 5), 'evaluation' (TD 6)
    debut           TIMESTAMPTZ NOT NULL DEFAULT now(),
    fin             TIMESTAMPTZ,
    statut          TEXT        NOT NULL DEFAULT 'en_cours',
    fenetre_debut   TIMESTAMPTZ,
    fenetre_fin     TIMESTAMPTZ,
    n_articles      INTEGER,
    hash_entree     TEXT,                              -- sha256 des articles en entree
    modele          TEXT,
    modele_version  TEXT,
    code_version    TEXT,                              -- sha git de l'image
    parametres      JSONB       NOT NULL DEFAULT '{}',
    metriques       JSONB       NOT NULL DEFAULT '{}',
    artefacts       JSONB       NOT NULL DEFAULT '{}',
    erreur          TEXT
);
CREATE INDEX IF NOT EXISTS runs_etape_debut ON runs (etape, debut DESC);

CREATE TABLE IF NOT EXISTS embeddings (
    propre_id  BIGINT      NOT NULL REFERENCES articles_propres (id) ON DELETE CASCADE,
    modele     TEXT        NOT NULL,
    vecteur    REAL[]      NOT NULL,
    cree_le    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (propre_id, modele)
);

CREATE TABLE IF NOT EXISTS themes (
    id         BIGSERIAL   PRIMARY KEY,
    run_id     TEXT        NOT NULL REFERENCES runs (run_id) ON DELETE CASCADE,
    rang       INTEGER     NOT NULL,                   -- 1 = le plus gros theme du run
    nom        TEXT        NOT NULL,
    mots_cles  TEXT[]      NOT NULL,
    taille     INTEGER     NOT NULL CHECK (taille > 0),
    cree_le    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (run_id, rang)
);

CREATE TABLE IF NOT EXISTS articles_themes (
    theme_id   BIGINT NOT NULL REFERENCES themes (id) ON DELETE CASCADE,
    propre_id  BIGINT NOT NULL REFERENCES articles_propres (id) ON DELETE CASCADE,
    proximite  REAL   NOT NULL,                        -- cosinus au centre du theme
    PRIMARY KEY (theme_id, propre_id)
);
