-- The Obsidian vault Almanac writes notes into. Notes hold copies; this database keeps the numbers.
CREATE TABLE vaults (
    id INTEGER PRIMARY KEY,
    -- Also written in a hidden file in the vault, so a moved or swapped folder is recognized.
    key TEXT NOT NULL UNIQUE,
    path TEXT NOT NULL,
    connected INTEGER NOT NULL DEFAULT 1 CHECK (connected IN (0, 1)),
    paused INTEGER NOT NULL DEFAULT 0 CHECK (paused IN (0, 1)),
    connected_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    last_sync_at TEXT,
    last_result TEXT CHECK (last_result IS NULL OR json_valid(last_result)),
    last_error TEXT
);
CREATE UNIQUE INDEX one_connected_vault ON vaults (connected) WHERE connected = 1;

CREATE TABLE vault_notes (
    vault_id INTEGER NOT NULL REFERENCES vaults (id),
    id TEXT NOT NULL,  -- the note's own permanent `id` property
    type TEXT NOT NULL,
    record TEXT NOT NULL,
    path TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('written', 'deleted', 'held')),
    problem TEXT,
    bytes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (vault_id, id)
);

-- Which sections each note was given. The fingerprint of each section sits in the note itself.
CREATE TABLE vault_blocks (
    vault_id INTEGER NOT NULL,
    note_id TEXT NOT NULL,
    block TEXT NOT NULL,
    template TEXT NOT NULL,
    owner TEXT NOT NULL DEFAULT 'almanac' CHECK (owner IN ('almanac', 'user')),
    PRIMARY KEY (vault_id, note_id, block),
    FOREIGN KEY (vault_id, note_id) REFERENCES vault_notes (vault_id, id)
);

-- A generated section the user edited. Both versions are kept, also after it is settled.
CREATE TABLE vault_conflicts (
    id INTEGER PRIMARY KEY,
    vault_id INTEGER NOT NULL,
    note_id TEXT NOT NULL,
    block TEXT NOT NULL,
    yours TEXT NOT NULL,
    almanac TEXT NOT NULL,
    found_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    settled_at TEXT,
    outcome TEXT CHECK (outcome IN ('kept_yours', 'used_almanac', 'went_away')),
    CHECK ((settled_at IS NULL) = (outcome IS NULL)),
    FOREIGN KEY (vault_id, note_id) REFERENCES vault_notes (vault_id, id)
);
CREATE UNIQUE INDEX one_open_conflict ON vault_conflicts (vault_id, note_id, block)
    WHERE settled_at IS NULL;
