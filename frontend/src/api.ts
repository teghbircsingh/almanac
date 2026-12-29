import { useCallback, useEffect, useRef, useState } from "react";

export type Market = {
  is_open: boolean;
  changes_at: string;
  early_close: boolean;
  holiday: string | null;
};
export type Source = {
  id: string;
  name: string;
  url: string;
  data_types: string;
  freshness: string;
  limitations: string;
  license: string;
  status: "planned" | "active" | "disabled";
  last_success_at: string | null;
  last_error: string | null;
};
export type Status = {
  version: string;
  storage: {
    app_bytes: number;
    app_limit_bytes: number;
    free_bytes: number;
    downloads_allowed: boolean;
    message: string;
  };
  last_backup_at: string | null;
  backup_count: number;
  sources: Source[];
};
export type Company = {
  id: number;
  name: string;
  ticker: string | null;
  facts_updated_at: string | null;
  last_price_on: string | null;
  fact_count: number;
};
export type Settings = { display_name: string; sec_contact_email: string; cash_rate: string };

export async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Almanac isn't responding. Check that it is still running, then try again.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? String(detail[0]?.msg ?? "").replace(/^Value error, /, "")
      : detail;
    throw new Error(message || "Something went wrong. Please try again.");
  }
  return data as T;
}

/** Loads from the local server. Old data stays visible if a refresh fails. */
export function useApi<T>(path: string, refreshMs?: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(
    () =>
      request<T>(path).then(
        (result) => {
          setData(result);
          setError(null);
        },
        (problem: Error) => setError(problem.message),
      ),
    [path],
  );

  useEffect(() => {
    void reload();
    // Coming back to the tab, or waking the Mac, refreshes straight away.
    const onVisible = () => document.visibilityState === "visible" && void reload();
    document.addEventListener("visibilitychange", onVisible);
    const timer = refreshMs ? setInterval(onVisible, refreshMs) : undefined;
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      clearInterval(timer);
    };
  }, [reload, refreshMs]);

  return { data, error, reload, setData };
}

/** Sends changes a moment after the last one. Old results stay until new ones arrive. */
export function useCalculation<T>(path: string, changes: unknown) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [again, setAgain] = useState(0);
  const latest = useRef(0);
  const first = useRef(true);
  const body = JSON.stringify(changes);
  useEffect(() => {
    const mine = ++latest.current;
    setBusy(true);
    const timer = setTimeout(
      () => {
        first.current = false;
        request<T>(path, "POST", JSON.parse(body))
          .then((result) => {
            if (mine !== latest.current) return; // a newer change is on its way
            setData(result);
            setError(null);
          })
          .catch((problem: Error) => mine === latest.current && setError(problem.message))
          .finally(() => mine === latest.current && setBusy(false));
      },
      first.current ? 0 : 300,
    );
    return () => clearTimeout(timer);
  }, [path, body, again]);
  return { data, error, busy, retry: () => setAgain((n) => n + 1) };
}

export type Listing = {
  ticker: string;
  name: string;
  exchange: string | null;
  cik: number;
  company_id: number | null;
};
export type SearchResult = { listed: number; has_email: boolean; results: Listing[] };
export type Entry = {
  id: string;
  title: string;
  what: string;
  why: string;
  watch_out: string;
  formula: string | null;
  related: string[];
};
export type Metric = {
  id: string;
  unit: "percent" | "times" | "money";
  lines: string[];
  history: { label: string; end: string; value: number | null; missing: string | null }[];
  filed_on: string | null;
  url: string | null;
};
export type Overview = {
  id: number;
  name: string;
  cik: number;
  ticker: string | null;
  exchange: string | null;
  industry: string | null;
  is_financial: boolean;
  facts_updated_at: string | null;
  currency: string | null;
  price: { day: string; close: number; change: number | null; previous_day: string | null } | null;
  market_cap: {
    value: number | null;
    missing: string | null;
    notes: string[];
    shares?: number;
    shares_period?: string;
    shares_filed_on?: string;
    shares_url?: string;
  };
  metrics: Metric[];
  warnings: string[];
  map_key: string | null;
};
/** [day, close as traded, split-adjusted, total return] */
export type PriceDay = [string, number, number, number];
export type Prices = {
  source: string;
  currency: string;
  freshness: string;
  days: PriceDay[];
  events: { kind: string; effective_on: string; ratio: string | null; cash_amount: string | null }[];
  spin_offs: number;
};
export type Figure = {
  value: number;
  filed_on: string;
  form: string;
  url: string;
  tag: string;
  basis: "reported" | "calculated";
  method: string | null;
  original_value: number | null;
  earlier: { value: number; filed_on: string; form: string; url: string }[];
  notes: string[];
};
export type Line = {
  id: string;
  label: string;
  statement: "income" | "balance" | "cash_flow";
  unit: "money" | "per_share" | "shares";
};
export type Statements = {
  currency: string | null;
  kind: "annual" | "quarterly";
  lines: Line[];
  periods: { start: string; end: string; label: string; figures: Record<string, Figure> }[];
  warnings: string[];
};

export type Used = {
  id: string;
  value: number;
  period: string | null;
  yours: boolean;
  method: string | null;
  filed_on: string | null;
  url: string | null;
};
export type Sensitivity = {
  title: string;
  row: string;
  rows: number[];
  columns: number[];
  cells: (number | null)[][];
};
export type Scenario = "bear" | "base" | "bull";
export type Unit = "share" | "equity" | "business";
export type ValueCell = {
  business: number | null;
  equity: number | null;
  share: number | null;
  above_price: boolean | null;
  terminal_share: number | null;
} | null;
type Reverse =
  | { missing: string }
  | {
      missing: null;
      solved_for: "growth" | "roe";
      value: number | null;
      revenue_in_ten_years: number | null;
      returns: Record<Scenario, number | null>;
      past: { label: string; value: number }[];
      margins: number[] | null;
      rates: number[];
      cells: (number | null)[][];
    };
type ValuationTop = {
  type: string;
  suggested_type: string;
  type_reason: string;
  types: { id: string; label: string }[];
  currency: string | null;
  price: Overview["price"];
  warnings: string[];
};
export type ValuationResult = ValuationTop &
  (
    | { problem: string }
    | {
        problem: null;
        method: "dcf" | "residual_income";
        basis: Used[];
        bridge: (Used & { sign: 1 | -1 })[];
        shares: Used | null;
        unit: Unit;
        rates: number[];
        scenarios: Record<Scenario, Record<string, number>>;
        shared: Record<string, number>;
        how: Record<string, string>;
        results: Record<Scenario, ValueCell[]>;
        years: Record<string, number>[];
        sensitivities: Sensitivity[];
        reverse: Reverse;
        runway: { years: number | null; reason: string | null; cash?: number; burn?: number; period?: string } | null;
      }
  );
export type Multiple = {
  id: string;
  value: number | null;
  missing: string | null;
  usual: { low: number; middle: number; high: number; years: number } | null;
  prices: { low: number; middle: number; high: number } | null;
  history: { end: string; day: string; close: number; value: number | null; missing: string | null }[];
};
export type Multiples = {
  missing: string | null;
  rows: Multiple[];
  price: Overview["price"];
  period?: string | null;
  filed_on?: string | null;
  url?: string | null;
};
export type SummaryData = {
  type_label: string;
  figures_to: string | null;
  price_on: string | null;
  sections: {
    id: string;
    title: string;
    items: {
      kind: "fact" | "calculated" | "estimate";
      text: string;
      about: string | null;
      sources: { label: string; filed_on: string; url: string | null }[];
    }[];
  }[];
  gaps: string[];
  not_covered: string[];
  questions: string[];
  status: string;
  status_reason: string;
};
export type DcfResult = {
  business: number;
  equity: number;
  share: number;
  terminal_share: number | null;
  years: Record<string, number>[];
  implied_growth: number | null;
  sensitivity: Sensitivity;
};

export type Warning = {
  id: string;
  title: string;
  because: string;
  check: string;
  sources: { label: string; filed_on: string; url: string | null }[];
};
export type Evidence = {
  publisher: string;
  document: string;
  url: string;
  filed_on: string;
  period_end: string;
  summary: string;
  find_text: string;
  amount: number | null;
  unit: "percent" | "USD" | "EUR" | null;
  amount_of: string | null;
  is_share: number;
};
export type Connection = {
  key: string;
  from: string;
  to: string;
  type: string;
  two_way: boolean;
  direct: boolean;
  confidence: "confirmed" | "reported" | "inferred";
  active: boolean;
  summary: string;
  provides: string | null;
  depends: string | null;
  importance: string | null;
  limits: string;
  first_seen: string;
  last_checked: string;
  added_by: "almanac" | "user";
  evidence: Evidence[];
  amount: Evidence | null;
};
export type MapEntity = {
  key: string;
  name: string;
  kind: string;
  ticker: string | null;
  sector: string | null;
  country: string | null;
  note: string | null;
  company_id: number | null;
  distance: number;
  parent: string | null;
  open: boolean;
  hidden: number;
};
export type ConnectionKind = {
  id: string;
  label: string;
  out: string;
  into: string;
  direct: boolean;
  two_way: boolean;
  why: string;
  effect: string;
  weaken: string;
  strengthen: string;
  monitor: string;
};
export type ConnectionMap = {
  center: string;
  nodes: MapEntity[];
  links: Connection[];
  kinds: ConnectionKind[];
  left_out: number;
  most: number;
};
export type Directory = {
  entities: { key: string; name: string; ticker: string | null; sector: string | null; connections: number }[];
  total: number;
  checked_on: string | null;
};
export type Spot = { x: number; y: number };
export type MapView = {
  center: string;
  opened: string[];
  hidden_types: string[];
  direct_only: boolean;
  show_ended: boolean;
  sector: string;
  country: string;
  spots: Record<string, Spot>;
};
export type SavedView = { id: number; name: string; created_at: string; state: MapView };

export type Check = {
  id: string;
  title: string;
  rule: string;
  passed: boolean | null;
  found: string;
  sources: { label: string; filed_on: string; url: string | null }[];
};
export type PricePosition = {
  position: "low" | "fair" | "high" | null;
  price: { day: string; close: number } | null;
  bear: number | null;
  base: number | null;
  bull: number | null;
  found: string;
};
/** How far ahead of owning everything, and in how many of the starting dates it was ahead. */
export type Gap = { ahead: number; won: number; of: number };
export type OutlookData = {
  labels: Record<string, string>;
  long: {
    rating: string;
    lean: "buy" | "hold" | "sell" | null;
    business: "strong" | "mixed" | "weak" | null;
    checks: Check[];
    price: PricePosition | null;
    missing: string | null;
    for: string[];
    against: string[];
    changes: string[];
    wait: string | null;
  };
  short: { rating: string; checks: Check[]; swing: number | null };
  price_on: string | null;
  figures_to: string | null;
  old_price: boolean;
  tested: {
    title: string;
    verdict: string;
    long: { label: string; count: number; one_year: Gap; three_years: Gap }[];
    short: { label: string; count: number; three_months: Gap }[];
    limits: string[];
  };
  past: {
    price_day: string;
    price: number;
    long_term: string;
    lean: string | null;
    short_term: string;
    since: number | null;
  }[];
};

export type VaultNote = {
  id: string;
  name: string;
  type: string;
  problem: string | null;
  updated_at: string;
  url: string;
};
export type VaultStatus =
  | { connected: false; suggested: string }
  | {
      connected: true;
      path: string;
      paused: boolean;
      amounts: boolean;
      last_sync_at: string | null;
      last_error: string | null;
      last_result: { created: number; updated: number; unchanged: number; problems: string[] } | null;
      notes: number;
      bytes: number;
      recent: VaultNote[];
      deleted: VaultNote[];
      held: VaultNote[];
      conflicts: { id: number; name: string; block: string; yours: string; almanac: string }[];
      home_url: string | null;
    };
export type VaultPreview = {
  path: string;
  problem: string | null;
  known: boolean;
  cloud: string | null;
  folders: { name: string; notes: number }[];
  samples: { path: string; text: string }[];
};

export type FlowStep = {
  id: string;
  label: string;
  kind: "total" | "change";
  amount: number;
  after: number;
  line: string | null;
  figure: Figure | null;
  method: string | null;
  per_100?: number;
  after_per_100?: number;
};
export type FlowPart = { steps: FlowStep[]; problem: string | null; takeaway: string | null };
export type MoneyFlowData = {
  currency: string | null;
  is_financial: boolean;
  years: { label: string; end: string; sales: FlowPart; cash: FlowPart }[];
  rows: { id: string; label: string; kind: "total" | "change"; line: string | null; values: (number | null)[]; change: number | null }[];
  row_years: { label: string; end: string }[];
  trend: string | null;
  warnings: string[];
};

export type DriverNode = {
  id: string;
  label: string;
  sign: string | null;
  was: number | null;
  now: number | null;
  unit: "money" | "per_share" | "shares";
  help: string;
  input: string | null;
  filed_on: string | null;
  url: string | null;
  basis: "reported" | "calculated";
  children: DriverNode[];
  ideas: { id: string; label: string; text: string }[];
  customers: { name: string; share: number; of: string; document: string; filed_on: string; url: string }[];
};
export type DriversData = {
  currency: string | null;
  profit:
    | { problem: string; label?: string }
    | {
        problem: null;
        label: string;
        end: string;
        tree: DriverNode;
        inputs: { id: string; label: string; help: string; start: number; low: number; high: number }[];
        yours: string[];
        effects: { id: string; label: string; effect: number; share: number | null }[];
        takeaway: string;
      };
  value:
    | { problem: string }
    | {
        problem: null;
        unit: Unit;
        currency: string | null;
        was: number | null;
        now: number | null;
        price: number | null;
        price_day: string | null;
        inputs: { id: string; label: string; help: string; in_case: boolean; start: number; now: number }[];
        effects: { id: string; label: string; step: number; up: number | null; down: number | null }[];
        basis: Used[];
        takeaway: string;
        warnings: string[];
        yours: string[];
      };
};

export type CompareChoice = { ref: string; name: string; ticker: string | null; company_id: number | null; map_key: string | null };
export type LinkSet = { nodes: { key: string; name: string }[]; links: Connection[]; kinds: ConnectionKind[] };
export type MovementWindow = {
  id: string;
  label: string;
  days: number;
  value: number | null;
  range: [number, number] | null;
  missing: string | null;
  from: string | null;
  to: string | null;
  market: number | null;
  market_range: [number, number] | null;
  market_missing: string | null;
  words: string | null;
  biggest: { day: string; a: number; b: number; without: number | null } | null;
};
export type Movement =
  | { missing: string; limits: string[] }
  | {
      missing: null;
      limits: string[];
      source: string;
      freshness: string;
      from: string;
      to: string;
      count: number;
      left_out: number;
      windows: MovementWindow[];
      rolling: { day: string; value: number }[];
      rolling_days: number;
      stability: string | null;
      unstable: boolean | null;
      points: [string, number, number][];
      market_fund: { ticker: string; name: string; to: string | null };
      market_words: string | null;
    };
type ComparedFigure = { value: number | null; missing: string | null; unit: Metric["unit"]; currency: string | null; filed_on: string | null; url: string | null };
type ComparedCompany = CompareChoice & { industry: string | null; sector: string | null; country: string | null; year: string | null };
export type Comparison = {
  a: ComparedCompany;
  b: ComparedCompany;
  takeaway: string;
  relations: LinkSet & {
    direct: string[];
    paths: { stops: string[]; links: string[]; indirect: boolean; ended: boolean }[];
    more_paths: number;
    shared: Partial<Record<"customers" | "suppliers" | "competitors", { key: string; name: string }[]>>;
    missing: string | null;
  };
  explanations: { id: string; title: string; state: "found" | "not_found" | "unknown"; text: string }[];
  figures: { missing: string | null; rows: { id: string; a: ComparedFigure; b: ComparedFigure }[]; differences: string[]; notes: string[] };
  movement: Movement;
};
export type ShapesData = LinkSet & {
  center: string;
  chain: Record<"-2" | "-1" | "1" | "2", { key: string; link: string; via: string | null }[]>;
  ecosystem: { name: string; members: { key: string; links: string[] }[] }[];
  depends: { key: string; link: string; side: "customer" | "supplier"; share: number | null }[];
};

// --- portfolios ---
export type PortfolioKind = "actual" | "hypothetical" | "research";
export type Portfolio = {
  id: number;
  name: string;
  kind: PortfolioKind;
  tracks_cash: boolean;
  archived_at: string | null;
  entries: number;
};
export type EntryKind = "buy" | "sell" | "deposit" | "withdrawal" | "dividend" | "interest" | "fee" | "split";
/** Money and shares stay text, exactly as saved. `amount` is the change in cash. */
export type PortfolioEntry = {
  id: number;
  kind: EntryKind;
  day: string;
  ticker: string | null;
  quantity: string | null;
  price: string | null;
  amount: string;
  fees: string;
  note: string | null;
  import_id: number | null;
};
export type Holding = {
  security_id: number;
  ticker: string;
  name: string;
  company_id: number | null;
  shares: number;
  cost: number;
  average_cost: number;
  price: { value: number; day: string; change: number | null; source: string } | null;
  value: number | null;
  gain: number | null;
  gain_percent: number | null;
  weight: number | null;
  old_price: boolean;
  dividends: number;
  realized: number;
  own_price_days: string[];
  lots: { day: string; shares: number; cost: number }[];
};
export type PortfolioReturn = { total: number; yearly: number | null; from: string; partial?: string | null };
export type ValueDay = { day: string; value: number | null; put_in: number; growth?: number };
export type Performance = {
  days: ValueDay[];
  to: string | null;
  time: PortfolioReturn | null;
  time_missing: string | null;
  money: PortfolioReturn | null;
  money_missing: string | null;
  latest_day: { day: string; change: number; percent: number | null } | null;
  waiting: number;
};
export type PortfolioView = {
  portfolio: Portfolio;
  problem: string | null;
  totals: {
    value: number | null;
    known_value: number;
    missing: string[];
    cash: number | null;
    money_in: number;
    money_out: number;
    put_in: number;
    cost: number;
    unrealized: number | null;
    realized: number;
    dividends: number;
    interest: number;
    fees: number;
    trade_fees: number;
    gain: number | null;
  } | null;
  holdings: Holding[];
  sold: { ticker: string; name: string; realized: number; dividends: number }[];
  performance: Performance | null;
  notes: { tone: "info" | "warn"; text: string }[];
  expected_day: string;
  imports: { id: number; file_name: string; imported_at: string; entries: number }[];
  entries: PortfolioEntry[];
};
export type ImportPreview = {
  header: string[];
  columns: Record<string, string>;
  problem: string | null;
  counts: { new: number; duplicate: number; skipped: number };
  new_tickers: string[];
  rows: {
    line: number;
    status: "new" | "duplicate" | "skipped";
    reason: string | null;
    kind: EntryKind | null;
    day: string | null;
    ticker: string | null;
    quantity: string | null;
    price: string | null;
    amount: string | null;
    fees: string;
    text: string;
  }[];
};

/** A figure, or the reason there is none. `market` is the same figure for the market fund. */
export type RiskFigure = { value: number | null; range: [number, number] | null; missing: string | null; market: number | null };
export type HealthCheck = { id: string; title: string; tone: "good" | "watch" | "unknown"; text: string; rule: string };
export type ExposureGroup = {
  name: string;
  known: boolean;
  value: number;
  weight: number;
  holdings: { ticker: string; weight: number; industry: string | null }[];
};
export type RiskFigures = {
  from: string | null;
  to: string | null;
  count: number;
  market_missing: string | null;
  cash_rate: number | null;
  falls: { day: string; value: number }[];
  fall: RiskFigure & { now: number | null; from: string | null; to: string | null; recovered: string | null };
  volatility: RiskFigure;
  beta: RiskFigure;
  sharpe: RiskFigure;
  sortino: RiskFigure;
};
export type FundComparison = {
  fund: { ticker: string; name: string; to: string | null; behind: boolean };
  missing: string | null;
  from: string | null;
  to: string | null;
  yours: number | null;
  market: number | null;
  growth: { from: string; yours: number; market: number } | null;
  days: { day: string; value: number | null; fund: number; put_in: number }[];
};
export type Exposure = {
  sectors: ExposureGroup[];
  places: ExposureGroup[];
  currencies: ExposureGroup[];
  cash: { value: number; weight: number } | null;
  largest: { ticker: string; weight: number }[];
  top_five: number;
  equal_holdings: number | null;
  correlation: {
    tickers: string[];
    cells: (number | null)[][];
    average: number | null;
    missing: string | null;
    closest: { a: string; b: string; value: number } | null;
    left_out: number;
    days: number;
  };
};
export type RiskReady = {
  ready: true;
  figures: RiskFigures;
  exposure: Exposure | null;
  health: HealthCheck[];
  not_covered: string[];
  missing: string[];
  comparison: FundComparison;
  betas: { ticker: string; value: number | null; range: [number, number] | null; days: number }[];
};
export type RiskData = RiskReady | { ready: false };
export type Route = { ticker: string; weight: number; share: number; fund: boolean };
export type HeldCompany = {
  key: string;
  name: string;
  ticker: string | null;
  company_id: number | null;
  matched: boolean;
  weight: number;
  direct: number;
  routes: Route[];
};
export type FundReport = { name: string; period_end: string; filed_on: string; url: string; shares: number; old: boolean };
export type LookGroup = { name: string; known: boolean; weight: number; companies: { name: string; weight: number }[] };
export type SharedPartner = {
  role: "customer" | "supplier";
  key: string;
  name: string;
  held: number | null;
  weight: number;
  companies: { key: string; name: string; weight: number; link: string }[];
};
export type OverlapReady = {
  ready: true;
  missing: null;
  opened: boolean;
  closed: string[];
  holdings: { ticker: string; weight: number; state: "company" | "fund" | "closed"; problem: string | null; report: FundReport | null }[];
  companies: HeldCompany[];
  company_count: number;
  in_companies: number;
  parts: { id: string; name: string; weight: number }[];
  cash: number | null;
  top_ten: number;
  equal: number | null;
  twice: { count: number; weight: number };
  pairs: { tickers: string[]; cells: number[][]; left_out: number } | null;
  sectors: LookGroup[];
  industries: LookGroup[];
  countries: LookGroup[];
  to_look_up: { count: number; weight: number };
  theme: { name: string; weight: number; companies: { key: string; name: string; weight: number; routes: string[] }[] };
  shared: SharedPartner[];
  map: ConnectionMap;
  limits: string[];
};
export type OverlapData = OverlapReady | { ready: false; missing: string };
export type LookMeasures = {
  largest: { name: string; weight: number } | null;
  top_ten: number;
  sector: { name: string; weight: number } | null;
  sector_unknown: number;
  theme: number;
  equal: number | null;
};
export type TryResult =
  | { ready: false; missing: string; can_open: boolean }
  | {
      ready: true;
      missing: null;
      ticker: string;
      name: string;
      amount: number;
      new_money: boolean;
      weight: number;
      is_fund: boolean;
      report: FundReport | null;
      before: LookMeasures;
      after: LookMeasures;
      verdict: { id: "more" | "less" | "mixed" | "same" | "unknown"; label: string; text: string };
      already: { share: number; new: number; new_count: number; rest: number };
      new_sectors: string[];
      shared: SharedPartner[];
      map: ConnectionMap;
      moves: { ticker: string; value: number; days: number; to: string }[];
    };
export type StressScenario = {
  id: string;
  title: string;
  assumes: string;
  amount: number | null;
  percent: number | null;
  missing: string | null;
  market: number | null;
  from: string | null;
  to: string | null;
  guessed: string[];
  rows: { ticker: string; change: number; amount: number; how: string }[];
};
export type StressData = {
  missing: string | null;
  value: number | null;
  scenarios: StressScenario[];
  sectors: string[];
  sector: string | null;
  holdings: { security_id: number; ticker: string }[];
  security_id: number | null;
};
export type HoldingRating = {
  security_id: number;
  ticker: string;
  company_id: number;
  weight: number | null;
  long: string;
  lean: "buy" | "hold" | "sell" | null;
  short: string;
  price_on: string | null;
};
export type Ratings = { holdings: HoldingRating[]; check: HealthCheck | null };

export type Stage = "researching" | "owned" | "passed" | "closed";
export type Horizon = "under_1" | "1_to_3" | "3_to_5" | "over_5";
export type AssumptionStatus = "supported" | "partly" | "contradicted" | "too_early" | "unknown" | "review" | "dropped";
export type Test = "at_least" | "at_most" | "rises" | "falls";
export type MeasureUnit = Metric["unit"] | "shares";
export type Cited = { label: string; filed_on: string; url: string | null };
export type Point = { text: string; from: "you" | "almanac"; url: string | null; sources: Cited[] };
export type SavedValuation = {
  id: number;
  saved_at: string;
  name: string | null;
  changes: Record<string, unknown>;
  result: {
    problem: string | null;
    unit: Unit | null;
    currency: string | null;
    price: { day: string; close: number } | null;
    rates: number[] | null;
    worth?: Record<Scenario, (number | null)[]>;
  };
};
export type MeasureReading = {
  label: string;
  end: string;
  value: number | null;
  missing: string | null;
  form: string | null;
  filed_on: string | null;
  url: string | null;
  restated: boolean;
};
export type Assumption = {
  id: number;
  made_at: string;
  statement: string;
  breaks: boolean;
  measure: string | null;
  test: Test | null;
  level: number | null;
  every: "annual" | "quarterly" | null;
  unit: MeasureUnit | null;
  start: MeasureReading | null;
  status: AssumptionStatus;
  status_label: string;
  by: "you" | "figures";
  why: string;
  results: (MeasureReading & { compared: number | null; passed: boolean | null })[];
  reviews: { made_at: string; status: AssumptionStatus; note: string; url: string | null }[];
};
export type Verdict = { id: "none" | "broken" | "look" | "holding" | "early"; label: string; text: string };
export type ThesisPrice = {
  then: number | null;
  then_day: string | null;
  now: number | null;
  now_day: string | null;
  change: number | null;
};
export type ThesisVersion = {
  version: number;
  made_at: string;
  stage: Stage;
  stage_label: string;
  price: number | null;
  price_day: string | null;
  summary: string;
  horizon: Horizon | null;
  horizon_label: string | null;
  for: Point[];
  against: Point[];
  wrong_if: string[];
  expected: string[];
  catalysts: string[];
  questions: string[];
  valuation: Omit<SavedValuation, "id"> | null;
  change_note: string | null;
  changed: { field: string; added: string[]; removed: string[] }[];
};
export type Thesis = {
  id: number;
  company_id: number;
  name: string;
  ticker: string | null;
  created_at: string;
  stage: Stage;
  stage_label: string;
  currency: string | null;
  verdict: Verdict;
  price: ThesisPrice;
  price_note: string | null;
  figures_to: string | null;
  versions: ThesisVersion[];
  assumptions: Assumption[];
  timeline: { at: string; kind: string; text: string; version: number | null; url: string | null }[];
};
export type ThesisRow = Pick<Thesis, "id" | "company_id" | "name" | "ticker" | "created_at" | "stage" | "stage_label" | "verdict" | "price"> & {
  summary: string;
  statuses: AssumptionStatus[];
};
export type ThesisChoices = {
  currency: string | null;
  measures: { id: string; unit: MeasureUnit; annual: MeasureReading | null; quarterly: MeasureReading | null }[];
  points: { for: { text: string; sources: Cited[] }[]; against: { text: string; sources: Cited[] }[] };
  valuations: { id: number; name: string | null; saved_at: string }[];
};
export type JournalKind = "bought" | "sold" | "passed" | "note";
export type JournalEntry = {
  id: number;
  written_at: string;
  kind: JournalKind;
  day: string;
  ticker: string | null;
  name: string | null;
  company_id: number | null;
  thesis_id: number | null;
  hold_months: number | null;
  price: number | null;
  price_day: string | null;
  amount: string | null;
  body: Record<string, string>;
  days_late: number | null;
  later: { id: number; written_at: string; text: string; mistake: boolean }[];
  mistake: boolean;
};

/** A total return and the market fund's, over exactly the same days. */
export type Outcome = {
  from: string;
  to: string;
  value: number;
  market: number | null;
  difference: number | null;
  market_missing: string | null;
  worth?: number;
  market_worth?: number | null;
};
export type OutcomeRow = { id: string; label: string; target: string; planned: boolean } & (
  | ({ state: "done"; missing: null } & Outcome)
  | { state: "waiting" | "missing"; missing: string | null }
);
export type Quality = "reasonable" | "mixed" | "weak" | "unsure";
export type Luck = "luck" | "both" | "reasons" | "unsure";
export type DecisionReview = {
  id: number;
  written_at: string;
  quality: Quality;
  quality_label: string;
  luck: Luck;
  luck_label: string;
  body: Record<string, string>;
  result: Outcome | null;
  apart: string;
};
export type DecisionRow = JournalEntry & {
  plan: string | null;
  prices_to: string | null;
  spin_offs: number;
  due_on: string;
  due: boolean;
  reviews: DecisionReview[];
  after: { missing: string | null; start: { day: string; close: number } | null; rows: OutcomeRow[]; so_far: Outcome | null };
};
export type LessonTopic = "reasoning" | "information" | "valuation" | "patience" | "feelings" | "luck" | "other";
export type Lesson = {
  id: number;
  written_at: string;
  topic: LessonTopic;
  topic_label: string;
  text: string;
  next_time: string | null;
  entry: { id: number; kind: JournalKind; day: string; ticker: string | null } | null;
  notes: { id: number; written_at: string; text: string; retired: boolean }[];
  retired: boolean;
};
export type Decision = DecisionRow & { fund: { ticker: string; name: string }; lessons: Lesson[] };
