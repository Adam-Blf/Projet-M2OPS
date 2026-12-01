-- 009 : remet la table sources au schema de la migration 002 sur une base creee par la V1.
--
-- Incident du 01/12 (docs/journal.md) : la base de production avait ete creee par la V1
-- (branche dev_emilien, schema en dur dans le code), avec une table sources aux colonnes
-- differentes (url, statut, dernier_passage...). La migration 002 fait CREATE TABLE IF NOT
-- EXISTS : elle a ete sautee sans erreur puis marquee appliquee, et la collecte a echoue sur
-- « column url_flux does not exist ».
--
-- Sur une base neuve, 002 a deja tout cree : chaque instruction ici est sans effet.
-- Rien n'est supprime : les colonnes de la V1 restent, elles perdent seulement leur NOT NULL
-- pour que l'inscription des nouvelles sources (src/sources_state.py) passe.

ALTER TABLE sources ADD COLUMN IF NOT EXISTS url_flux           TEXT;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS actif              BOOLEAN     NOT NULL DEFAULT true;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS derniere_reussite  TIMESTAMPTZ;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS echecs_consecutifs INTEGER     NOT NULL DEFAULT 0;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS derniere_erreur    TEXT;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS en_sommeil_depuis  TIMESTAMPTZ;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS etag               TEXT;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS last_modified      TEXT;
ALTER TABLE sources ADD COLUMN IF NOT EXISTS mis_a_jour_le      TIMESTAMPTZ NOT NULL DEFAULT now();

DO $$
DECLARE
    col TEXT;
BEGIN
    -- reprendre ce que la V1 savait deja
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'sources'
                 AND column_name = 'url') THEN
        UPDATE sources SET url_flux = url WHERE url_flux IS NULL;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'sources'
                 AND column_name = 'dernier_succes') THEN
        UPDATE sources SET derniere_reussite = dernier_succes WHERE derniere_reussite IS NULL;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'sources'
                 AND column_name = 'erreur') THEN
        UPDATE sources SET derniere_erreur = erreur WHERE derniere_erreur IS NULL;
    END IF;

    -- les colonnes V1 obligatoires bloqueraient l'INSERT des nouvelles sources
    FOREACH col IN ARRAY ARRAY['dernier_passage', 'dernier_run_id', 'statut'] LOOP
        IF EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_schema = current_schema() AND table_name = 'sources'
                     AND column_name = col AND is_nullable = 'NO') THEN
            EXECUTE format('ALTER TABLE sources ALTER COLUMN %I DROP NOT NULL', col);
        END IF;
    END LOOP;

    -- url_flux obligatoire comme dans 002, une fois rempli
    IF NOT EXISTS (SELECT 1 FROM sources WHERE url_flux IS NULL) THEN
        ALTER TABLE sources ALTER COLUMN url_flux SET NOT NULL;
    END IF;
END
$$;
