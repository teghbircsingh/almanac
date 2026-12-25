-- When each address was last downloaded, so we do not ask again too soon.
CREATE TABLE fetches (
    url TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES sources (id),
    fetched_at TEXT NOT NULL,
    bytes INTEGER NOT NULL
) WITHOUT ROWID;

-- The SEC's list of who uses which ticker today. A lookup aid, not identity.
CREATE TABLE sec_listings (
    ticker TEXT PRIMARY KEY,
    cik INTEGER NOT NULL,
    name TEXT NOT NULL,
    exchange TEXT
) WITHOUT ROWID;
CREATE INDEX sec_listings_cik ON sec_listings (cik);

ALTER TABLE companies ADD COLUMN industry TEXT;
ALTER TABLE companies ADD COLUMN facts_updated_at TEXT;

-- The provider's own ID, so loading the same event twice adds nothing.
ALTER TABLE corporate_actions ADD COLUMN external_id TEXT;
CREATE UNIQUE INDEX corporate_actions_external ON corporate_actions (source_id, external_id);
