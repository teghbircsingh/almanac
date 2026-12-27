-- The relationship map. Replaces the unused table from 0001, which linked only companies
-- and allowed a single source for each link.
DROP TABLE relationships;

CREATE TABLE entities (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    kind TEXT NOT NULL CHECK (kind IN
        ('company', 'product', 'technology', 'commodity', 'theme', 'factor', 'undisclosed')),
    -- The SEC's number stays the same when a ticker changes, so it is the link to `companies`.
    cik INTEGER UNIQUE,
    ticker TEXT,
    sector TEXT,
    country TEXT,
    note TEXT
);

CREATE TABLE connections (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL UNIQUE,
    from_id INTEGER NOT NULL REFERENCES entities (id),
    to_id INTEGER NOT NULL REFERENCES entities (id),
    type TEXT NOT NULL CHECK (type IN
        ('supplies', 'manufactures', 'licenses', 'owns', 'invests', 'partners', 'competes')),
    two_way INTEGER NOT NULL CHECK (two_way IN (0, 1)),
    direct INTEGER NOT NULL CHECK (direct IN (0, 1)),
    confidence TEXT NOT NULL CHECK (confidence IN ('confirmed', 'reported', 'inferred')),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    summary TEXT NOT NULL,
    provides TEXT,
    depends TEXT,
    importance TEXT,
    limits TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    last_checked TEXT NOT NULL,
    added_by TEXT NOT NULL DEFAULT 'almanac' CHECK (added_by IN ('almanac', 'user')),
    CHECK (from_id <> to_id),
    UNIQUE (from_id, to_id, type)
);
CREATE INDEX connections_to ON connections (to_id);

-- A connection may have several. A newer report adds a row and never replaces an older one.
CREATE TABLE connection_evidence (
    id INTEGER PRIMARY KEY,
    connection_id INTEGER NOT NULL REFERENCES connections (id),
    publisher TEXT NOT NULL,
    document TEXT NOT NULL,
    url TEXT NOT NULL CHECK (url LIKE 'https://%'),
    filed_on TEXT NOT NULL,
    period_end TEXT NOT NULL,
    summary TEXT NOT NULL,
    find_text TEXT NOT NULL,
    amount REAL,
    unit TEXT CHECK (unit IN ('percent', 'USD', 'EUR')),
    amount_of TEXT,
    is_share INTEGER NOT NULL DEFAULT 0 CHECK (is_share IN (0, 1)),
    CHECK ((amount IS NULL) = (unit IS NULL) AND (amount IS NULL) = (amount_of IS NULL)),
    CHECK (is_share = 0 OR unit = 'percent'),
    UNIQUE (connection_id, url, period_end)
);

CREATE TABLE saved_views (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    state_json TEXT NOT NULL CHECK (json_valid(state_json)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
