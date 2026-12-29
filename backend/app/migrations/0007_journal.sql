-- The journal, assumptions and saved valuations. Theses themselves are in 0001.
-- What you believed is kept as you wrote it. Later thoughts are added beside it, never over it.
CREATE TRIGGER theses_no_update BEFORE UPDATE ON theses
BEGIN SELECT RAISE(ABORT, 'thesis history is append-only'); END;
CREATE TRIGGER theses_no_delete BEFORE DELETE ON theses
BEGIN SELECT RAISE(ABORT, 'thesis history is append-only'); END;

CREATE TABLE assumptions (
    id INTEGER PRIMARY KEY,
    thesis_id INTEGER NOT NULL REFERENCES theses (id),
    made_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    statement TEXT NOT NULL,
    -- 1: if this proves wrong, the whole thesis is wrong.
    breaks INTEGER NOT NULL CHECK (breaks IN (0, 1)),
    measure TEXT,  -- empty when no reported figure can test it
    test TEXT CHECK (test IN ('at_least', 'at_most', 'rises', 'falls')),
    level REAL,
    every TEXT CHECK (every IN ('annual', 'quarterly')),
    known_to TEXT,  -- newest period already reported. Only later ones count as evidence.
    start_json TEXT CHECK (start_json IS NULL OR json_valid(start_json)),
    CHECK ((measure IS NULL) = (test IS NULL) AND (measure IS NULL) = (every IS NULL)),
    CHECK ((level IS NOT NULL) = (test IS NOT NULL AND test IN ('at_least', 'at_most')))
);
CREATE INDEX assumptions_thesis ON assumptions (thesis_id);
CREATE TABLE assumption_reviews (
    id INTEGER PRIMARY KEY,
    assumption_id INTEGER NOT NULL REFERENCES assumptions (id),
    made_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    status TEXT NOT NULL CHECK (status IN
        ('supported', 'partly', 'contradicted', 'too_early', 'unknown', 'dropped')),
    note TEXT NOT NULL,
    url TEXT,
    known_to TEXT
);
CREATE INDEX reviews_assumption ON assumption_reviews (assumption_id);

CREATE TABLE journal_entries (
    id INTEGER PRIMARY KEY,
    written_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    kind TEXT NOT NULL CHECK (kind IN ('bought', 'sold', 'passed', 'note')),
    day TEXT NOT NULL,
    ticker TEXT,
    security_id INTEGER REFERENCES securities (id),
    thesis_id INTEGER REFERENCES theses (id),
    price REAL,
    price_day TEXT,
    amount TEXT,  -- dollars, only if the user typed it. Left out of Obsidian unless they opt in.
    body_json TEXT NOT NULL CHECK (json_valid(body_json)),
    CHECK ((price IS NULL) = (price_day IS NULL))
);
CREATE INDEX journal_day ON journal_entries (day);
CREATE TABLE journal_additions (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES journal_entries (id),
    written_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    text TEXT NOT NULL,
    mistake INTEGER NOT NULL DEFAULT 0 CHECK (mistake IN (0, 1))
);
CREATE INDEX additions_entry ON journal_additions (entry_id);

CREATE TRIGGER assumptions_no_update BEFORE UPDATE ON assumptions
BEGIN SELECT RAISE(ABORT, 'assumptions are append-only'); END;
CREATE TRIGGER assumptions_no_delete BEFORE DELETE ON assumptions
BEGIN SELECT RAISE(ABORT, 'assumptions are append-only'); END;
CREATE TRIGGER reviews_no_update BEFORE UPDATE ON assumption_reviews
BEGIN SELECT RAISE(ABORT, 'reviews are append-only'); END;
CREATE TRIGGER reviews_no_delete BEFORE DELETE ON assumption_reviews
BEGIN SELECT RAISE(ABORT, 'reviews are append-only'); END;
CREATE TRIGGER journal_no_update BEFORE UPDATE ON journal_entries
BEGIN SELECT RAISE(ABORT, 'the journal is append-only'); END;
CREATE TRIGGER journal_no_delete BEFORE DELETE ON journal_entries
BEGIN SELECT RAISE(ABORT, 'the journal is append-only'); END;
CREATE TRIGGER additions_no_update BEFORE UPDATE ON journal_additions
BEGIN SELECT RAISE(ABORT, 'the journal is append-only'); END;
CREATE TRIGGER additions_no_delete BEFORE DELETE ON journal_additions
BEGIN SELECT RAISE(ABORT, 'the journal is append-only'); END;

-- Assumptions from the Valuation tab. A thesis keeps its own copy, so these may be deleted.
CREATE TABLE saved_valuations (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies (id),
    saved_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    name TEXT,
    changes_json TEXT NOT NULL CHECK (json_valid(changes_json)),
    result_json TEXT NOT NULL CHECK (json_valid(result_json))
);
CREATE INDEX saved_valuations_company ON saved_valuations (company_id);

ALTER TABLE vaults ADD COLUMN amounts INTEGER NOT NULL DEFAULT 0 CHECK (amounts IN (0, 1));
