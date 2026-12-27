-- Every rating, kept as it was given. Later we can see how each one turned out.
CREATE TABLE outlook_log (
    id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES securities (id),
    made_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    price_day TEXT NOT NULL,
    price REAL NOT NULL CHECK (price > 0),
    rules TEXT NOT NULL,
    long_term TEXT NOT NULL,
    lean TEXT CHECK (lean IN ('buy', 'hold', 'sell')),
    short_term TEXT NOT NULL,
    body_json TEXT NOT NULL CHECK (json_valid(body_json)),
    UNIQUE (security_id, price_day, rules)
);
CREATE TRIGGER outlook_log_no_update BEFORE UPDATE ON outlook_log
BEGIN SELECT RAISE(ABORT, 'the rating record is append-only'); END;
CREATE TRIGGER outlook_log_no_delete BEFORE DELETE ON outlook_log
BEGIN SELECT RAISE(ABORT, 'the rating record is append-only'); END;
