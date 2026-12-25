-- Times are UTC ISO-8601 text. Money the user enters is decimal text, never floating point.

CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) WITHOUT ROWID;

-- Every place data comes from, with its rules and health.
CREATE TABLE sources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    data_types TEXT NOT NULL,
    freshness TEXT NOT NULL CHECK (freshness IN
        ('real-time', 'delayed', 'end-of-day', 'historical', 'estimated')),
    limitations TEXT NOT NULL,
    license TEXT NOT NULL,
    monthly_cost_usd TEXT NOT NULL DEFAULT '0',
    status TEXT NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'active', 'disabled')),
    last_success_at TEXT,
    last_error TEXT
) WITHOUT ROWID;

CREATE TABLE job_runs (
    id INTEGER PRIMARY KEY,
    job TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    outcome TEXT CHECK (outcome IN ('success', 'partial', 'failed', 'interrupted')),
    detail TEXT
);
CREATE INDEX job_runs_recent ON job_runs (job, started_at DESC);

-- Companies. Tickers change hands, so they are dated and never used as identity.
CREATE TABLE companies (
    id INTEGER PRIMARY KEY,
    cik INTEGER UNIQUE,
    name TEXT NOT NULL,
    sic_code TEXT,
    fiscal_year_end TEXT,
    valuation_family TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE securities (
    id INTEGER PRIMARY KEY,
    company_id INTEGER REFERENCES companies (id),
    kind TEXT NOT NULL CHECK (kind IN ('stock', 'etf', 'adr', 'index', 'other')),
    name TEXT NOT NULL,
    exchange TEXT,
    currency TEXT NOT NULL DEFAULT 'USD',
    delisted_on TEXT
);
CREATE INDEX securities_company ON securities (company_id);
CREATE TABLE ticker_history (
    ticker TEXT NOT NULL,
    security_id INTEGER NOT NULL REFERENCES securities (id),
    valid_from TEXT NOT NULL,
    valid_to TEXT,
    PRIMARY KEY (ticker, valid_from)
) WITHOUT ROWID;

-- Reported financials. A restated number is a new row with a later filed_on, so
-- we can always ask "what was known on this date?".
CREATE TABLE filings (
    id INTEGER PRIMARY KEY,
    company_id INTEGER NOT NULL REFERENCES companies (id),
    accession TEXT NOT NULL UNIQUE,
    form TEXT NOT NULL,
    filed_on TEXT NOT NULL,
    period_end TEXT,
    url TEXT
);
CREATE INDEX filings_company ON filings (company_id, filed_on DESC);
CREATE TABLE concepts (
    id INTEGER PRIMARY KEY,
    taxonomy TEXT NOT NULL,
    tag TEXT NOT NULL,
    unit TEXT NOT NULL,
    UNIQUE (taxonomy, tag, unit)
);
CREATE TABLE facts (
    company_id INTEGER NOT NULL REFERENCES companies (id),
    concept_id INTEGER NOT NULL REFERENCES concepts (id),
    period_start TEXT NOT NULL DEFAULT '',  -- '' marks a point-in-time balance
    period_end TEXT NOT NULL,
    filing_id INTEGER NOT NULL REFERENCES filings (id),
    value REAL NOT NULL,
    PRIMARY KEY (company_id, concept_id, period_end, period_start, filing_id)
) WITHOUT ROWID;

-- Prices exactly as traded; adjustments are calculated from corporate_actions.
CREATE TABLE prices_daily (
    security_id INTEGER NOT NULL REFERENCES securities (id),
    day TEXT NOT NULL,
    source_id TEXT NOT NULL REFERENCES sources (id),
    open REAL, high REAL, low REAL,
    close REAL NOT NULL CHECK (close >= 0),
    volume REAL,
    PRIMARY KEY (security_id, day, source_id)
) WITHOUT ROWID;
CREATE TABLE corporate_actions (
    id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES securities (id),
    kind TEXT NOT NULL CHECK (kind IN ('split', 'cash_dividend', 'spin_off', 'merger', 'other')),
    effective_on TEXT NOT NULL,
    ratio TEXT,
    cash_amount TEXT,
    detail TEXT,
    source_id TEXT NOT NULL REFERENCES sources (id)
);
CREATE INDEX corporate_actions_security ON corporate_actions (security_id, effective_on);

-- Economic data keeps every revision and when it was published.
CREATE TABLE macro_series (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    unit TEXT NOT NULL,
    source_id TEXT NOT NULL REFERENCES sources (id)
) WITHOUT ROWID;
CREATE TABLE macro_observations (
    series_id TEXT NOT NULL REFERENCES macro_series (id),
    period TEXT NOT NULL,
    published_at TEXT NOT NULL,
    value REAL NOT NULL,
    PRIMARY KEY (series_id, period, published_at)
) WITHOUT ROWID;

-- Real and hypothetical portfolios are permanently distinct.
CREATE TABLE portfolios (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('actual', 'hypothetical', 'research')),
    currency TEXT NOT NULL DEFAULT 'USD',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    archived_at TEXT
);
CREATE TRIGGER portfolio_kind_is_fixed BEFORE UPDATE OF kind ON portfolios
WHEN OLD.kind <> NEW.kind
BEGIN SELECT RAISE(ABORT, 'a portfolio cannot switch between real and hypothetical'); END;
CREATE TABLE transactions (
    id INTEGER PRIMARY KEY,
    portfolio_id INTEGER NOT NULL REFERENCES portfolios (id),
    security_id INTEGER REFERENCES securities (id),
    kind TEXT NOT NULL CHECK (kind IN
        ('buy', 'sell', 'deposit', 'withdrawal', 'dividend', 'interest', 'fee', 'split')),
    occurred_on TEXT NOT NULL,
    quantity TEXT,
    price TEXT,
    amount TEXT NOT NULL,
    fees TEXT NOT NULL DEFAULT '0',
    note TEXT,
    import_key TEXT,
    UNIQUE (portfolio_id, import_key)  -- importing the same file twice adds nothing
);
CREATE INDEX transactions_portfolio ON transactions (portfolio_id, occurred_on);
CREATE TABLE watchlist (
    security_id INTEGER PRIMARY KEY REFERENCES securities (id),
    added_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    note TEXT
);

-- Evidence, relationships, and the append-only research record.
CREATE TABLE evidence (
    id INTEGER PRIMARY KEY,
    company_id INTEGER REFERENCES companies (id),
    source_id TEXT REFERENCES sources (id),
    url TEXT NOT NULL,
    summary TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN
        ('fact', 'estimate', 'interpretation', 'speculation')),
    published_at TEXT,
    retrieved_at TEXT NOT NULL
);
CREATE TABLE relationships (
    id INTEGER PRIMARY KEY,
    from_company_id INTEGER NOT NULL REFERENCES companies (id),
    to_company_id INTEGER NOT NULL REFERENCES companies (id),
    kind TEXT NOT NULL,
    confidence TEXT NOT NULL CHECK (confidence IN ('confirmed', 'likely', 'speculative')),
    evidence_id INTEGER NOT NULL REFERENCES evidence (id),
    CHECK (from_company_id <> to_company_id)
);
CREATE TABLE theses (
    id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES securities (id),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE thesis_versions (
    thesis_id INTEGER NOT NULL REFERENCES theses (id),
    version INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    author TEXT NOT NULL CHECK (author IN ('user', 'code', 'ai')),
    classification TEXT NOT NULL,
    price_at_writing REAL,
    body_json TEXT NOT NULL CHECK (json_valid(body_json)),
    PRIMARY KEY (thesis_id, version)
);
CREATE TABLE predictions (
    id INTEGER PRIMARY KEY,
    thesis_id INTEGER REFERENCES theses (id),
    made_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    statement TEXT NOT NULL,
    resolves_on TEXT NOT NULL,
    resolution_rule TEXT NOT NULL,
    baseline TEXT NOT NULL
);
CREATE TABLE prediction_outcomes (
    id INTEGER PRIMARY KEY,
    prediction_id INTEGER NOT NULL REFERENCES predictions (id),
    resolved_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    outcome TEXT NOT NULL CHECK (outcome IN ('true', 'false', 'unresolvable')),
    evidence_id INTEGER REFERENCES evidence (id),
    note TEXT
);

-- History cannot be rewritten to look smarter afterwards.
CREATE TRIGGER thesis_versions_no_update BEFORE UPDATE ON thesis_versions
BEGIN SELECT RAISE(ABORT, 'thesis history is append-only'); END;
CREATE TRIGGER thesis_versions_no_delete BEFORE DELETE ON thesis_versions
BEGIN SELECT RAISE(ABORT, 'thesis history is append-only'); END;
CREATE TRIGGER predictions_no_update BEFORE UPDATE ON predictions
BEGIN SELECT RAISE(ABORT, 'predictions are append-only'); END;
CREATE TRIGGER predictions_no_delete BEFORE DELETE ON predictions
BEGIN SELECT RAISE(ABORT, 'predictions are append-only'); END;
CREATE TRIGGER outcomes_no_update BEFORE UPDATE ON prediction_outcomes
BEGIN SELECT RAISE(ABORT, 'outcomes are append-only'); END;
CREATE TRIGGER outcomes_no_delete BEFORE DELETE ON prediction_outcomes
BEGIN SELECT RAISE(ABORT, 'outcomes are append-only'); END;

INSERT INTO sources (id, name, url, data_types, freshness, limitations, license) VALUES
('sec-edgar', 'SEC EDGAR', 'https://www.sec.gov/edgar', 'Filings and reported financials',
 'historical', 'At most 10 requests a second. Filing pages need a contact email.', 'US government, public'),
('alpaca', 'Alpaca Market Data (free)', 'https://docs.alpaca.markets/docs/about-market-data-api',
 'Share prices since 2016; indicative options', 'delayed',
 'Market-wide prices lag 15 minutes. Free options quotes are modified, not tradable.', 'Personal account terms'),
('tiingo', 'Tiingo (free)', 'https://www.tiingo.com', 'Longer price history', 'end-of-day',
 '500 symbols a month, 50 requests an hour.', 'Personal use only; no sharing'),
('us-treasury', 'US Treasury', 'https://home.treasury.gov', 'Treasury yields', 'end-of-day',
 'Published after the close on business days.', 'US government, public'),
('bls', 'Bureau of Labor Statistics', 'https://www.bls.gov/developers/', 'Inflation and jobs',
 'historical', 'Monthly, and later revised. Daily request limits.', 'US government, public'),
('bea', 'Bureau of Economic Analysis', 'https://www.bea.gov', 'GDP, spending, PCE inflation',
 'historical', 'Several revisions per release. Not yet tested.', 'US government, public'),
('ny-fed', 'New York Fed', 'https://markets.newyorkfed.org', 'Overnight interest rates',
 'end-of-day', 'Published the next business day.', 'Terms to confirm in M7'),
('cboe', 'Cboe', 'https://www.cboe.com', 'VIX history', 'end-of-day',
 'Daily values only.', 'Terms to confirm in M7');
