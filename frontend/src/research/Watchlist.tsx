import { Eye } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { type DecisionRow, request, useApi } from "../api";
import { Explain } from "../components/Explain";
import { Badge, Button, Change, EmptyState, Loading, Problem } from "../components/ui";
import { calendarDate, dayOf, price } from "../format";
import { KINDS } from "./words";

const ADD = "/research?tab=journal&kind=passed";

export function GetPrices({ onDone }: { onDone: () => Promise<unknown> | void }) {
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState<string | null>(null);
  async function load() {
    setBusy(true);
    setSaid(null);
    try {
      const { problems } = await request<{ loaded: number; problems: string[] }>("decisions/prices", "POST");
      await onDone();
      setSaid(problems.length ? problems.join(" ") : "Prices are up to date.");
    } catch (error) {
      setSaid((error as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div>
      <Button tone="quiet" disabled={busy} onClick={load}>{busy ? "Downloading…" : "Get latest prices"}</Button>
      <p className="mt-1 text-sm text-muted">Sends the tickers of your decisions, and SPY, to Alpaca. Nothing else.</p>
      <p role="status" className="text-sm">{said}</p>
    </div>
  );
}

function Item({ d }: { d: DecisionRow }) {
  const last = d.reviews.at(-1);
  const ready = d.after.rows.filter((r) => r.state === "done").map((r) => r.label);
  const now = d.after.so_far;
  return (
    <li className="py-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <Link to={`/research/decisions/${d.id}`} className="text-lg font-medium underline underline-offset-4">{d.name ?? d.ticker}</Link>
        {d.due && <Badge tone="warn">Ready for a look back</Badge>}
        {last && <Badge>Decision judged: {last.quality_label.toLowerCase()}</Badge>}
      </div>
      <p className="line-clamp-2 wrap-anywhere">{d.body.why}</p>
      <p className="figures text-sm text-muted">
        Passed {calendarDate(d.day)}{d.after.start && `, at ${price(d.after.start.close)}`}.{" "}
        {d.plan && `Planned time: ${d.plan}. `}
        {!d.due && !last && `Look back on ${calendarDate(d.due_on)}. `}
      </p>
      {d.after.missing ? (
        <p className="text-sm text-muted">
          {d.after.missing}{" "}
          {!d.company_id && <Link to="/companies" className="underline underline-offset-4">Download the company</Link>}
        </p>
      ) : last && now ? (
        <p className="figures flex flex-wrap items-center gap-x-2 text-sm text-muted">
          Since then: <Change percent={now.value * 100} /> Market:{" "}
          {now.market === null ? "unavailable" : <Change percent={now.market * 100} />} up to {calendarDate(now.to)}
        </p>
      ) : (
        <p className="text-sm text-muted">
          {ready.length ? `Results are in for ${ready.join(", ")}. Open it to judge the decision first.` : "No results yet. The first one comes after a week."}
        </p>
      )}
    </li>
  );
}

/** Companies you decided not to buy. In order of date, never of gain. */
export function Watchlist() {
  const { data, error, reload } = useApi<DecisionRow[]>("decisions");
  if (error && !data) return <Problem message={error} onRetry={reload} />;
  if (!data) return <Loading label="Opening your watchlist…" />;
  const passed = data.filter((d) => d.kind === "passed");
  const others = data.filter((d) => d.kind !== "passed" && d.due);
  const add = "inline-flex min-h-11 items-center rounded-full bg-accent px-5 text-sm font-medium text-card transition-colors hover:bg-accent-deep";
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start gap-4">
        <Link to={ADD} className={add}>Add a company you passed on</Link>
        {data.length > 0 && <GetPrices onDone={reload} />}
      </div>
      {passed.length === 0 ? (
        <EmptyState icon={Eye} title="Nothing on your paper watchlist">
          <p>When you look at a company and decide not to buy, write down why. Later you can see what followed, beside the whole market, and judge your thinking fairly.</p>
          <Explain id="paper_watchlist">Why keep this list</Explain>
        </EmptyState>
      ) : (
        <section>
          <p className="max-w-2xl text-muted">
            Results stay folded away until you have judged the decision. A share that rose does not make passing a mistake, and one that
            fell does not make it wise.
          </p>
          <Explain id="decision_quality">Decision and result</Explain>
          <ul className="mt-4 divide-y divide-line border-y border-line">{passed.map((d) => <Item key={d.id} d={d} />)}</ul>
        </section>
      )}
      {others.length > 0 && (
        <section>
          <h2 className="text-xl">Also ready for a look back</h2>
          <ul className="mt-2 space-y-1">
            {others.map((d) => (
              <li key={d.id}>
                <Link to={`/research/decisions/${d.id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
                  {KINDS[d.kind]} {d.name ?? d.ticker}, {calendarDate(d.day)}
                </Link>
                {d.reviews.length > 0 && <span className="text-sm text-muted"> Last look: {dayOf(d.reviews.at(-1)!.written_at)}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
