import { useState } from "react";
import { type StressData, type StressScenario, useCalculation } from "../api";
import { field } from "../components/data";
import { Explain } from "../components/Explain";
import { NumberField } from "../components/Field";
import { Grid } from "../components/Tables";
import { Card, Change, Loading, Problem } from "../components/ui";
import { calendarDate, percent } from "../format";
import { gain } from "./words";

function Scenario({ s }: { s: StressScenario }) {
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h3 className="font-medium">{s.title}</h3>
        {s.amount !== null && (
          <p className="figures"><span className="text-xl">{gain(s.amount)}</span> {s.percent !== null && <Change percent={s.percent * 100} />}</p>
        )}
      </div>
      <p className="text-muted">
        {s.assumes} {s.from && s.market !== null && `The market fund fell ${percent(Math.abs(s.market))} from ${calendarDate(s.from)} to ${calendarDate(s.to!)}.`}
      </p>
      {s.missing && <p>Unavailable. <span className="text-muted">{s.missing}</span></p>}
      {s.guessed.length > 0 && <p className="text-sm text-gold">Rough guess for {s.guessed.join(", ")}: too few prices to know how it moves with the market.</p>}
      {s.rows.length > 0 && (
        <details>
          <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Show each holding<span className="sr-only">: {s.title}</span></summary>
          <Grid label={`Each holding: ${s.title}`} corner="Holding" columns={["Change", "Amount", "Why"]} rows={s.rows.map((r) => ({ head: r.ticker, cells: [<Change key="c" percent={r.change * 100} />, gain(r.amount), r.how] }))} />
        </details>
      )}
    </li>
  );
}

export function Stress({ portfolio }: { portfolio: number }) {
  const [asked, setAsked] = useState<{ market: number; sector: string | null; sector_fall: number; security: number | null; company_fall: number }>({
    market: 0.2, sector: null, sector_fall: 0.3, security: null, company_fall: 0.5,
  });
  const { data, error, busy, retry } = useCalculation<StressData>(`portfolios/${portfolio}/stress`, asked);
  const set = (key: keyof typeof asked, value: number | string | null) => setAsked((old) => ({ ...old, [key]: value }));
  const fall = (key: "market" | "sector_fall" | "company_fall", label: string) => (
    <NumberField label={label} unit="%" min={1} max={100} value={asked[key]} onChange={(v) => v !== null && set(key, v)} />
  );
  return (
    <Card title="What if?">
      <p className="text-muted">
        <Explain id="stress_test">Stress tests</Explain> on what you hold today. They are sums with simple assumptions, not predictions. Cash stays the same in all of them.
      </p>
      {error && <Problem message={error} onRetry={retry} />}
      {!data && !error && <Loading label="Working out the falls…" />}
      {data?.missing && <p className="mt-3">Unavailable. <span className="text-muted">{data.missing}</span></p>}
      {data && !data.missing && (
        <>
          <div className="mt-4 grid items-start gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
            {fall("market", "The market falls")}
            {data.sector && (
              <div>
                {fall("sector_fall", "One sector falls")}
                <select aria-label="Which sector" className={field} value={data.sector} onChange={(e) => set("sector", e.target.value)}>
                  {data.sectors.map((s) => <option key={s}>{s}</option>)}
                </select>
              </div>
            )}
            <div>
              {fall("company_fall", "One holding falls")}
              <select aria-label="Which holding" className={field} value={data.security_id!} onChange={(e) => set("security", Number(e.target.value))}>
                {data.holdings.map((h) => <option key={h.security_id} value={h.security_id}>{h.ticker}</option>)}
              </select>
            </div>
          </div>
          <ul className="mt-2 divide-y divide-line" aria-busy={busy}>
            {data.scenarios.map((s) => <Scenario key={s.id} s={s} />)}
          </ul>
          <p className="text-sm text-muted">Shocks to oil, inflation or interest rates by themselves need economic data, which comes later.</p>
        </>
      )}
    </Card>
  );
}
