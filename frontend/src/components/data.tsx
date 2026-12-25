import { type FormEvent, useState } from "react";
import { type Company, request, useApi } from "../api";
import { calendarDate, dateTime } from "../format";
import { Button, Card, Loading, Problem } from "./ui";

export const field =
  "mt-1 block min-h-11 w-full rounded-xl border border-control bg-card px-4 text-ink";

type Result = { ok: boolean; text: string } | null;

function Outcome({ result }: { result: Result }) {
  return (
    <p role="status" className={result?.ok ? "text-positive" : "text-negative"}>
      {result?.text}
    </p>
  );
}

/** Keys go from here to the macOS Keychain. The server never sends them back. */
export function PriceKeys({ onChanged }: { onChanged: () => void }) {
  const keys = useApi<{ saved: boolean }>("keys/alpaca");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Result>(null);

  async function change(action: () => Promise<{ saved: boolean }>, done: string) {
    setBusy(true);
    setResult(null);
    try {
      keys.setData(await action());
      setResult({ ok: true, text: done });
    } catch (error) {
      setResult({ ok: false, text: (error as Error).message });
    } finally {
      setBusy(false);
      onChanged();
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    void change(async () => {
      const next = await request<{ saved: boolean }>("keys/alpaca", "PUT", {
        key_id: values.get("key_id"),
        secret: values.get("secret"),
      });
      form.reset();
      return next;
    }, "Keys tested and saved in your Keychain.");
  }

  return (
    <Card title="Prices from Alpaca" aside="Optional, free">
      {keys.error && <Problem message={keys.error} onRetry={keys.reload} />}
      {!keys.error && !keys.data && <Loading label="Checking for saved keys…" />}
      {keys.data?.saved && (
        <div className="space-y-4">
          <p>Your keys are saved in this Mac's Keychain.</p>
          <Button
            tone="quiet"
            disabled={busy}
            onClick={() =>
              change(() => request("keys/alpaca", "DELETE"), "Keys removed from your Keychain.")
            }
          >
            Remove keys
          </Button>
        </div>
      )}
      {keys.data && !keys.data.saved && (
        <form onSubmit={submit} className="max-w-lg space-y-5" autoComplete="off">
          <p className="text-muted">
            Create a free paper (practice) account at{" "}
            <a
              href="https://alpaca.markets"
              target="_blank"
              rel="noreferrer"
              className="underline underline-offset-4"
            >
              alpaca.markets
            </a>
            , then paste its two keys here. Almanac only reads prices and has no code that can trade.
          </p>
          <label className="block font-medium">
            Key ID
            <input name="key_id" className={field} required spellCheck={false} autoComplete="off" />
          </label>
          <label className="block font-medium">
            Secret key
            <input name="secret" type="password" className={field} required autoComplete="off" />
          </label>
          <Button type="submit" disabled={busy}>
            {busy ? "Testing…" : "Test and save"}
          </Button>
        </form>
      )}
      <div className="mt-4">
        <Outcome result={result} />
      </div>
    </Card>
  );
}

export function Companies({ onChanged }: { onChanged: () => void }) {
  const companies = useApi<Company[]>("companies");
  const [ticker, setTicker] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Result>(null);

  async function load(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setResult(null);
    try {
      const loaded = await request<Company & { price_problem: string | null }>(
        "companies",
        "POST",
        { ticker },
      );
      setResult({
        ok: true,
        text: `${loaded.name}: financials are up to date.${
          loaded.price_problem ? ` Prices unavailable: ${loaded.price_problem}` : " Prices too."
        }`,
      });
      setTicker("");
      await companies.reload();
    } catch (error) {
      setResult({ ok: false, text: (error as Error).message });
    } finally {
      setBusy(false);
      onChanged();
    }
  }

  return (
    <Card title="Company data" aside="From the SEC">
      <form onSubmit={load} className="flex max-w-lg flex-wrap items-end gap-4">
        <label className="block grow font-medium">
          Ticker
          <input
            className={field}
            value={ticker}
            maxLength={10}
            required
            autoCapitalize="characters"
            autoComplete="off"
            spellCheck={false}
            onChange={(e) => setTicker(e.target.value)}
          />
        </label>
        <Button type="submit" disabled={busy || !ticker.trim()}>
          {busy ? "Downloading…" : "Download"}
        </Button>
      </form>
      <div className="mt-3">
        <Outcome result={result} />
      </div>
      {companies.error && <Problem message={companies.error} onRetry={companies.reload} />}
      {!companies.error && !companies.data && <Loading label="Loading companies…" />}
      {companies.data?.length === 0 && (
        <p className="text-muted">
          Nothing downloaded yet. Company pages that show this data arrive in milestone 3.
        </p>
      )}
      <ul className="divide-y divide-line">
        {companies.data?.map((c) => (
          <li key={c.id} className="py-4">
            <p className="font-medium">
              {c.name} {c.ticker && <span className="text-muted">{c.ticker}</span>}
            </p>
            <p className="text-muted">
              <span className="figures">{c.fact_count.toLocaleString("en-US")}</span> reported
              figures{c.facts_updated_at && `, checked ${dateTime(c.facts_updated_at)}`}.{" "}
              {c.last_price_on
                ? `End-of-day prices to ${calendarDate(c.last_price_on)}.`
                : "Prices unavailable."}
            </p>
          </li>
        ))}
      </ul>
    </Card>
  );
}
