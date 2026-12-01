-- 010 : une histoire porte sa rubrique et le nombre de medias qui en parlent (refonte du
-- 01/12 : edition par rubriques et section « En bref », rang par nombre de sources).
ALTER TABLE themes ADD COLUMN IF NOT EXISTS rubrique   TEXT;
ALTER TABLE themes ADD COLUMN IF NOT EXISTS nb_sources INTEGER;
