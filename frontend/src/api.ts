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
