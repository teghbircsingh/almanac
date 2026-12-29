import { type FormEvent, type ReactNode, useState } from "react";
import { type Exposure, type ExposureGroup, type FundComparison, type RiskFigure, type RiskFigures, type RiskReady, request } from "../api";
import { field } from "../components/data";
import { Explain } from "../components/Explain";
import { dollars, LineChart } from "../components/LineChart";
import { Grid } from "../components/Tables";
import { Button, Card, Change } from "../components/ui";
import { calendarDate, percent } from "../format";
import { Stress } from "./Stress";
import { money } from "./words";

const two = (value: number) => value.toFixed(2).replace("-", "−");

function useAction() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  async function run(work: () => Promise<unknown>, done: string) {
    setBusy(true);
    setMessage(null);
    try {
      await work();
      setMessage({ ok: true, text: done });
    } catch (error) {
      setMessage({ ok: false, text: (error as Error).message });
    } finally {
      setBusy(false);
    }
  }
  return { busy, run, status: <p role="status" className={message?.ok ? "text-positive" : "text-negative"}>{message?.text}</p> };
}

function Market({ c, reload }: { c: FundComparison; reload: () => Promise<void> }) {
  const { busy, run, status } = useAction();
  const { fund } = c;
  const ahead = c.missing ? 0 : c.yours! - c.market!;
  const months = c.days.filter((d, i) => i === c.days.length - 1 || d.day.slice(0, 7) !== c.days[i + 1].day.slice(0, 7));
  return (
    <Card title="Compared with the market" aside={c.to ? `End of day, to ${calendarDate(c.to)}` : undefined}>
      {c.missing ? (
        <p>Unavailable. <span className="text-muted">{c.missing}</span></p>
      ) : (
        <>
          <p className="text-lg">
            {Math.abs(ahead) < 0.005
              ? `You have the same as if your money had gone into ${fund.ticker}.`
              : `You have ${money(Math.abs(ahead))} ${ahead > 0 ? "more" : "less"} than if the same money had gone into ${fund.ticker} on the same days.`}
          </p>
          <dl className="figures mt-4 flex flex-wrap gap-x-12 gap-y-3">
            <div><dt className="flex min-h-11 items-center text-sm text-muted">Your portfolio</dt><dd className="font-serif text-3xl">{money(c.yours!)}</dd></div>
            <div><dt className="text-sm text-muted"><Explain id="same_deposits">Same money in {fund.ticker}</Explain></dt><dd className="font-serif text-3xl">{money(c.market!)}</dd></div>
          </dl>
          {c.growth && (
            <p className="mt-4 flex flex-wrap items-center gap-x-2">
              Leaving out when you added money, since {calendarDate(c.growth.from)}: your investments <Change percent={c.growth.yours * 100} /> and {fund.ticker} <Change percent={c.growth.market * 100} />
            </p>
          )}
          <LineChart
            label="Your portfolio and the market fund"
            days={c.days.map((d) => d.day)}
            lines={[
              { name: "Your portfolio", values: c.days.map((d) => d.value), look: "main" },
              { name: `Same money in ${fund.ticker}`, values: c.days.map((d) => d.fund), look: "other" },
              { name: "Money put in, less money taken out", values: c.days.map((d) => d.put_in), look: "base" },
            ]}
            say={(i) => {
              const d = c.days[i];
              return `${calendarDate(d.day)}: yours ${d.value === null ? "unavailable" : money(d.value)}, ${fund.ticker} ${money(d.fund)}, ${money(d.put_in)} put in`;
            }}
            tick={dollars}
          />
          <details className="mt-2">
            <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Show month ends as a table</summary>
            <Grid
              label="Month ends beside the market fund"
              corner="Last day of data"
              columns={["Your portfolio", fund.ticker, "Money put in"]}
              rows={months.toReversed().map((d) => ({ head: calendarDate(d.day), cells: [d.value === null ? "Unavailable" : money(d.value), money(d.fund), money(d.put_in)] }))}
            />
          </details>
          <p className="mt-2 text-sm text-muted">
            {fund.name} holds about 500 large US companies. Its dividends are reinvested here, and trading costs are left out. Your own missing dividends and idle
            cash make your side look worse. A short time says little about skill.
          </p>
        </>
      )}
      <div className="mt-4 flex flex-wrap items-center gap-4 border-t border-line pt-4">
        <Button
          tone={fund.behind ? "primary" : "quiet"}
          disabled={busy}
          onClick={() => run(async () => { await request("market-fund", "POST"); await reload(); }, "Prices of the market fund are up to date.")}
        >
          {busy ? "Downloading…" : fund.to ? "Update the market fund" : "Download the market fund"}
        </Button>
        <p className="min-w-0 basis-64 grow text-sm text-muted">
          {fund.to ? `Prices from Alpaca, to ${calendarDate(fund.to)}.` : "Free, a few megabytes."} This asks Alpaca for {fund.ticker} only, and sends nothing about you.
        </p>
        {status}
      </div>
    </Card>
  );
}

function Figure(props: { id: string; title: string; f: RiskFigure; show: (v: number) => string; says: ReactNode; market?: boolean }) {
  const { f, show } = props;
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h3 className="font-medium"><Explain id={props.id}>{props.title}</Explain></h3>
        {f.value !== null && (
          <p className="figures">
            <span className="text-2xl">{show(f.value)}</span>
            {props.market !== false && <span className="ml-3 text-sm text-muted">Market: {f.market === null ? "unavailable" : show(f.market)}</span>}
          </p>
        )}
      </div>
      {f.value === null ? <p>Unavailable. <span className="text-muted">{f.missing}</span></p> : <p className="text-muted">{props.says}</p>}
      {f.value !== null && f.range && <p className="text-sm text-muted">Likely range: {show(f.range[0])} to {show(f.range[1])}.</p>}
    </li>
  );
}

function CashRate({ rate, reload }: { rate: number | null; reload: () => Promise<void> }) {
  const { busy, run, status } = useAction();
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = String(new FormData(event.currentTarget).get("rate")).replace(/[%\s]/g, "");
    void run(async () => { await request("settings", "PUT", { cash_rate: typed }); await reload(); }, "Saved.");
  }
  return (
    <form onSubmit={save} className="mt-2 border-t border-line pt-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="block w-56 font-medium">
          Interest on safe cash, % a year
          <input name="rate" inputMode="decimal" autoComplete="off" className={field} defaultValue={rate === null ? "" : Number((rate * 100).toFixed(3))} />
        </label>
        <Button type="submit" tone="quiet" disabled={busy}>Save rate</Button>
        {status}
      </div>
      <p className="mt-2 text-sm text-muted">
        Your own entry, used only by the last two figures. The yield of 3-month US Treasury bills is the usual choice; the US Treasury publishes it for free. One rate is used for the
        whole period, so pick an average.
      </p>
    </form>
  );
}

function Ride({ f, reload }: { f: RiskFigures; reload: () => Promise<void> }) {
  const { fall } = f;
  return (
    <Card title="How rough was the ride?" aside={f.from && f.to ? `${calendarDate(f.from)} to ${calendarDate(f.to)}` : undefined}>
      <p className="text-muted">Deposits and withdrawals are taken out first, so they cannot hide a fall. All of this describes the past, not what comes next.</p>
      {f.from && f.market_missing && <p className="mt-2 text-sm text-muted">No market figures: {f.market_missing}</p>}
      <ul className="mt-2 divide-y divide-line">
        <Figure
          id="largest_fall" title="Largest fall" f={fall} show={percent}
          says={!fall.from
            ? "It has not closed below an earlier high yet."
            : <>From {calendarDate(fall.from)} to {calendarDate(fall.to!)}. {fall.recovered ? `Made good by ${calendarDate(fall.recovered)}.` : `Not made good yet: it is ${percent(Math.abs(fall.now!))} below its high now.`}</>}
        />
        <Figure
          id="volatility" title="Volatility" f={f.volatility} show={percent}
          says={f.volatility.value !== null && `In a usual month the value moved up or down by up to about ${percent(f.volatility.value / Math.sqrt(12))}. About one month in three moves more.`}
        />
        <Figure
          id="beta" title="Beta" f={f.beta} show={two} market={false}
          says={f.beta.value !== null && `When the market moved 1%, this portfolio moved about ${two(f.beta.value)}% on average. The market itself is 1.`}
        />
        <Figure id="sharpe" title="Sharpe ratio" f={f.sharpe} show={two} says="Return above safe cash for each unit of swing. The range is wide because a few years of data say little." />
        <Figure id="sortino" title="Sortino ratio" f={f.sortino} show={two} says="The same idea, but only the bad days count as risk." />
      </ul>
      <CashRate rate={f.cash_rate} reload={reload} />
      {f.falls.length > 1 && (
        <details className="mt-4">
          <summary className="min-h-11 cursor-pointer py-2.5 underline underline-offset-4">Show every fall over time</summary>
          <LineChart
            label="Distance below the highest point so far"
            days={f.falls.map((d) => d.day)}
            lines={[{ name: "Below the highest point", values: f.falls.map((d) => d.value * 100), look: "main" }]}
            say={(i) => `${calendarDate(f.falls[i].day)}: ${f.falls[i].value > -0.0005 ? "at its highest point" : `${percent(Math.abs(f.falls[i].value))} below its highest point`}`}
            tick={(v) => `${v < 0 ? "−" : ""}${Number(Math.abs(v).toFixed(2))}%`}
          />
        </details>
      )}
    </Card>
  );
}

function Bars({ label, groups }: { label: string; groups: (ExposureGroup | { name: string; weight: number; holdings: never[] })[] }) {
  return (
    <ul aria-label={label} className="space-y-3">
      {groups.map((g) => (
        <li key={g.name}>
          <div className="flex items-baseline justify-between gap-4">
            <span>{g.name}</span>
            <span className="figures font-medium">{percent(g.weight)}</span>
          </div>
          <div aria-hidden className="mt-1 h-2 rounded-full bg-ivory">
            <div className="h-2 rounded-full bg-accent" style={{ width: `${Math.max(0, Math.min(100, g.weight * 100))}%` }} />
          </div>
          {g.holdings.length > 0 && <p className="mt-1 text-sm text-muted">{g.holdings.map((h) => `${h.ticker} ${percent(h.weight)}${h.industry ? ` (${h.industry})` : ""}`).join(", ")}</p>}
        </li>
      ))}
    </ul>
  );
}

function Owned({ e }: { e: Exposure }) {
  const cash = e.cash && Math.abs(e.cash.weight) > 0.0005 ? [{ name: "Cash", weight: e.cash.weight, holdings: [] as never[] }] : [];
  return (
    <Card title="Where your money is">
      <div className="grid gap-8 lg:grid-cols-2">
        <div>
          <h3 className="mb-3 font-medium"><Explain id="sector_split">By sector</Explain></h3>
          <Bars label="By sector" groups={[...e.sectors, ...cash]} />
        </div>
        <div className="space-y-6">
          <div>
            <h3 className="font-medium"><Explain id="equal_holdings">Largest holdings</Explain></h3>
            <p>
              The largest {e.largest.length === 1 ? "is" : `${e.largest.length} are`} {percent(e.top_five)} of the total: {e.largest.map((l) => `${l.ticker} ${percent(l.weight)}`).join(", ")}.
            </p>
            {e.equal_holdings !== null && <p className="text-muted">Spread about as well as {e.equal_holdings.toFixed(1)} equal holdings.</p>}
          </div>
          <div>
            <h3 className="mb-3 font-medium"><Explain id="currency_exposure">Currency and country</Explain></h3>
            <p className="mb-3 text-muted">Every price here is in US dollars. This shows the currency each company keeps its books in.</p>
            <Bars label="By reporting currency" groups={e.currencies.map((g) => ({ ...g, holdings: g.holdings.map((h) => ({ ...h, industry: null })) }))} />
            <p className="mt-3 text-sm text-muted">{e.places.map((g) => `${g.name}: ${percent(g.weight)}`).join(". ")}. US companies can also earn most of their sales abroad; that split is not available yet.</p>
          </div>
        </div>
      </div>
      <p className="mt-4 text-sm text-muted">Sectors are Almanac's own groups, made from the SEC's industry codes. “Not known” means a fund, or a company you have not downloaded. The Same bet? tab opens your funds.</p>
    </Card>
  );
}

function Together({ c }: { c: Exposure["correlation"] }) {
  return (
    <Card title="Do your holdings move together?" aside="Past year">
      {c.missing ? (
        <p>Unavailable. <span className="text-muted">{c.missing}</span></p>
      ) : (
        <>
          <p>
            The average <Explain id="correlation">correlation</Explain> is {two(c.average!)}. {c.closest && `${c.closest.a} and ${c.closest.b} move together most, at ${two(c.closest.value)}.`}
          </p>
          <div className="mt-3">
            <Grid
              label="Correlation between holdings"
              corner="Holding"
              columns={c.tickers}
              rows={c.tickers.map((t, i) => ({ head: t, cells: c.cells[i].map((v, j) => (i === j ? <span key={j} className="text-muted">–</span> : v === null ? "Unknown" : <span key={j} className={v >= 0.7 ? "font-semibold" : ""}>{two(v)}</span>)) }))}
            />
          </div>
          <p className="mt-3 text-sm text-muted">
            1 means always together, 0 means no pattern. Bold is 0.70 or more. Up to {c.days} shared trading days, dividends included; “Unknown” means too few.
            {c.left_out > 0 && ` The ${c.left_out} smallest holdings are left out.`} In a crisis most shares fall together, whatever this says.
          </p>
        </>
      )}
    </Card>
  );
}

export function Risk({ portfolio, data, reload }: { portfolio: number; data: RiskReady; reload: () => Promise<void> }) {
  return (
    <div className="space-y-6">
      <Market c={data.comparison} reload={reload} />
      <Ride f={data.figures} reload={reload} />
      {data.exposure ? (
        <>
          <Owned e={data.exposure} />
          <Together c={data.exposure.correlation} />
        </>
      ) : (
        <Card title="Where your money is">
          <p>Unavailable. <span className="text-muted">{data.missing.length ? `No price for ${data.missing.join(", ")}.` : "You hold no shares in this portfolio."}</span></p>
        </Card>
      )}
      <Stress key={data.comparison.fund.to} portfolio={portfolio} />
    </div>
  );
}
