-- Looking back at decisions, and lessons. The decisions themselves are journal entries (0007).
-- Months you planned to hold or wait, so the plan can be checked on its own date.
ALTER TABLE journal_entries ADD COLUMN hold_months INTEGER
    CHECK (hold_months IS NULL OR hold_months BETWEEN 1 AND 600);

CREATE TABLE decision_reviews (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES journal_entries (id),
    written_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    -- Two separate answers: was it a sensible decision, and what decided the result.
    quality TEXT NOT NULL CHECK (quality IN ('reasonable', 'mixed', 'weak', 'unsure')),
    luck TEXT NOT NULL CHECK (luck IN ('luck', 'both', 'reasons', 'unsure')),
    body_json TEXT NOT NULL CHECK (json_valid(body_json)),
    -- What had happened by then. Null when no price could show it.
    result_json TEXT CHECK (result_json IS NULL OR json_valid(result_json))
);
CREATE INDEX decision_reviews_entry ON decision_reviews (entry_id);

CREATE TABLE lessons (
    id INTEGER PRIMARY KEY,
    written_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    topic TEXT NOT NULL CHECK (topic IN
        ('reasoning', 'information', 'valuation', 'patience', 'feelings', 'luck', 'other')),
    text TEXT NOT NULL,
    next_time TEXT,
    entry_id INTEGER REFERENCES journal_entries (id)
);
CREATE TABLE lesson_notes (
    id INTEGER PRIMARY KEY,
    lesson_id INTEGER NOT NULL REFERENCES lessons (id),
    written_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    text TEXT NOT NULL,
    -- The newest note decides whether you still hold the lesson to be true.
    retired INTEGER NOT NULL CHECK (retired IN (0, 1))
);
CREATE INDEX lesson_notes_lesson ON lesson_notes (lesson_id);

CREATE TRIGGER decision_reviews_no_update BEFORE UPDATE ON decision_reviews
BEGIN SELECT RAISE(ABORT, 'decision reviews are append-only'); END;
CREATE TRIGGER decision_reviews_no_delete BEFORE DELETE ON decision_reviews
BEGIN SELECT RAISE(ABORT, 'decision reviews are append-only'); END;
CREATE TRIGGER lessons_no_update BEFORE UPDATE ON lessons
BEGIN SELECT RAISE(ABORT, 'lessons are append-only'); END;
CREATE TRIGGER lessons_no_delete BEFORE DELETE ON lessons
BEGIN SELECT RAISE(ABORT, 'lessons are append-only'); END;
CREATE TRIGGER lesson_notes_no_update BEFORE UPDATE ON lesson_notes
BEGIN SELECT RAISE(ABORT, 'lessons are append-only'); END;
CREATE TRIGGER lesson_notes_no_delete BEFORE DELETE ON lesson_notes
BEGIN SELECT RAISE(ABORT, 'lessons are append-only'); END;
