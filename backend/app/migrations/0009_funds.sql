-- What funds hold, from the monthly reports (form N-PORT) they file with the SEC.
-- Which fund a ticker belongs to. One registrant can run hundreds of funds, called series.
CREATE TABLE fund_listings (
    ticker TEXT PRIMARY KEY,
    cik INTEGER NOT NULL,
    series_id TEXT NOT NULL
) WITHOUT ROWID;

-- The answer for each ticker you asked about. No fund_key: it is not a fund, or files no such report.
CREATE TABLE fund_checks (
    ticker TEXT PRIMARY KEY,
    fund_key TEXT,
    is_fund INTEGER NOT NULL CHECK (is_fund IN (0, 1)),
    problem TEXT,
    checked_at TEXT NOT NULL,
    CHECK (fund_key IS NULL OR is_fund = 1)
) WITHOUT ROWID;

-- A newer report is a new row, so the older ones stay with their dates.
CREATE TABLE fund_reports (
    id INTEGER PRIMARY KEY,
    fund_key TEXT NOT NULL,
    accession TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    period_end TEXT NOT NULL,
    filed_on TEXT NOT NULL,
    url TEXT NOT NULL CHECK (url LIKE 'https://www.sec.gov/%'),
    -- Percent of the fund in bonds, cash, derivatives and the rest. Shares are listed one by one.
    other_json TEXT NOT NULL CHECK (json_valid(other_json))
);
CREATE INDEX fund_reports_fund ON fund_reports (fund_key, period_end DESC, filed_on DESC);
CREATE TABLE fund_holdings (
    report_id INTEGER NOT NULL REFERENCES fund_reports (id),
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('share', 'fund')),
    country TEXT,
    percent REAL NOT NULL,
    PRIMARY KEY (report_id, position)
) WITHOUT ROWID;

-- The SEC's industry code of companies inside funds that you have not downloaded.
CREATE TABLE company_industries (
    cik INTEGER PRIMARY KEY,
    sic_code TEXT,
    industry TEXT,
    fetched_at TEXT NOT NULL
);
