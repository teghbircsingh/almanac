import { useCallback, useEffect, useState } from "react";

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
export type Settings = { display_name: string; sec_contact_email: string };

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
