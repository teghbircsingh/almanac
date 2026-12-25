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
