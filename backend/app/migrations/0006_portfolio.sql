-- With cash tracking off, each purchase counts as money put in and each sale as money taken out.
ALTER TABLE portfolios ADD COLUMN tracks_cash INTEGER NOT NULL DEFAULT 1
    CHECK (tracks_cash IN (0, 1));

-- One row per imported file, so an import can be undone. The file itself is never kept.
CREATE TABLE portfolio_imports (
    id INTEGER PRIMARY KEY,
    portfolio_id INTEGER NOT NULL REFERENCES portfolios (id),
    file_name TEXT NOT NULL,
    imported_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
-- In transactions, "amount" is the change in cash, fees included: minus for a purchase.
-- For a split, "quantity" is the number of extra shares received.
ALTER TABLE transactions ADD COLUMN import_id INTEGER REFERENCES portfolio_imports (id);

-- Prices the user typed, for funds the price source does not cover. Kept apart from downloads.
CREATE TABLE own_prices (
    security_id INTEGER NOT NULL REFERENCES securities (id),
    day TEXT NOT NULL,
    price TEXT NOT NULL,
    PRIMARY KEY (security_id, day)
) WITHOUT ROWID;
