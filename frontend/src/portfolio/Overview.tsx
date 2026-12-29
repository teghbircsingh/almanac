import { type FormEvent, type ReactNode, useState } from "react";
import { Link } from "react-router";
import { type Holding, type PortfolioReturn, type PortfolioView, type Ratings, type RiskData, request } from "../api";
import { field } from "../components/data";
import { Dialog } from "../components/Dialog";
import { Explain } from "../components/Explain";
import { Grid } from "../components/Tables";
import { Badge, Button, Card, Change } from "../components/ui";
import { calendarDate, percent } from "../format";
import { Health } from "./Health";
import { ValueChart } from "./ValueChart";
import { gain, money, shares } from "./words";

function Return(props: { id: string; title: string; found: PortfolioReturn | null; missing: string | null; to: string | null; says: string }) {
  const { found } = props;
  return (
    <div>
      <h3 className="font-medium"><Explain id={props.id}>{props.title}</Explain></h3>
      {found ? (
        <>
          <p className="text-2xl"><Change percent={found.total * 100} /></p>
          <p className="text-sm text-muted">
            {calendarDate(found.from)} to {calendarDate(props.to!)}.{" "}
            {found.yearly === null ? "No yearly rate yet, because this covers less than a year." : `${percent(found.yearly)} a year.`}{" "}
            {found.partial}
          </p>
        </>
      ) : (
        <p>Unavailable. <span className="text-muted">{props.missing}</span></p>
      )}
      <p className="mt-1 text-sm text-muted">{props.says}</p>
    </div>
  );
}

function HoldingDialog(props: { portfolio: number; h: Holding; onClose: () => void; onChange: (v: PortfolioView) => void }) {
  const { h } = props;
  const [problem, setProblem] = useState<string | null>(null);
  const path = `portfolios/${props.portfolio}/own-prices/${h.security_id}`;

  async function send(run: () => Promise<PortfolioView>) {
    setProblem(null);
    try {
      props.onChange(await run());
    } catch (error) {
      setProblem((error as Error).message);
    }
  }
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void send(() => request(path, "PUT", { day: form.get("day"), price: String(form.get("price")).replace(/[$,\s]/g, "") }));
  }

  return (
    <Dialog title={h.ticker} onClose={props.onClose}>
      <p className="text-muted">{h.name}</p>
      {h.company_id !== null && (
        <Link to={`/companies/${h.company_id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">Open the company page</Link>
      )}
      <Grid
        label="Purchases still held"
        corner="Bought"
        columns={["Shares now", "Cost"]}
        rows={h.lots.map((lot) => ({ head: calendarDate(lot.day), cells: [shares(lot.shares), money(lot.cost)] }))}
      />
      <p className="text-sm text-muted">
        Oldest shares are counted as sold first. Fees are part of the cost. Earned so far from sales: {gain(h.realized)}, from dividends: {money(h.dividends)}.
      </p>
      <details open={!h.price}>
        <summary className="min-h-11 cursor-pointer py-2.5 underline underline-offset-4">Type a price yourself</summary>
        <p className="text-sm text-muted">For funds the price source does not cover. A downloaded price for the same day always wins.</p>
        <form onSubmit={save} className="mt-3 flex flex-wrap items-end gap-3">
          <label className="block font-medium">Date<input name="day" type="date" required className={field} /></label>
          <label className="block w-32 font-medium">Price<input name="price" inputMode="decimal" required autoComplete="off" className={field} /></label>
          <Button type="submit">Save price</Button>
        </form>
        <ul className="mt-2">
          {h.own_price_days.map((day) => (
            <li key={day} className="flex items-center gap-3 text-sm">
              Your price for {calendarDate(day)}
              <button type="button" className="min-h-11 underline underline-offset-4" onClick={() => send(() => request(`${path}/${day}`, "DELETE"))}>Remove</button>
            </li>
          ))}
        </ul>
      </details>
      {problem && <p role="alert" className="text-negative">{problem}</p>}
    </Dialog>
  );
}

/** Almanac's own rating of a company held, worked out separately because it takes longer. */
function Rating({ h, ratings, error }: { h: Holding; ratings: Ratings | null; error: string | null }) {
  if (h.company_id === null) return <span className="text-muted">Not downloaded</span>;
  const found = ratings?.holdings.find((r) => r.security_id === h.security_id);
  if (!found) return <span className="text-muted">{error ? "Unavailable" : "Working…"}</span>;
  return (
    <span>
      {found.lean ? { buy: "Leans buy", hold: "Leans hold", sell: "Leans sell" }[found.lean] : "Not rated"}
      <span className="block text-sm text-muted">{found.lean ? found.long : "Too little data"}</span>
      <span className="block text-sm text-muted">Short term: {found.short}</span>
    </span>
  );
}

export function Overview(props: {
  view: PortfolioView;
  risk: RiskData | null;
  riskError: string | null;
  ratings: Ratings | null;
  ratingsError: string | null;
  onChange: (v: PortfolioView) => void;
  prices: ReactNode;
}) {
  const { view, risk, ratings } = props;
  const checks = risk?.ready ? [...(ratings?.check ? [ratings.check] : []), ...risk.health] : [];
  const [open, setOpen] = useState<number | null>(null);
  const t = view.totals!;
  const p = view.performance!;
  const holding = view.holdings.find((h) => h.security_id === open);
  const parts: [string, string, number | null][] = [
    ["realized_gain", "Gains on shares you sold", t.realized],
    ["unrealized_gain", "Gains on shares you hold", t.unrealized],
    ["", "Dividends", t.dividends],
    ["", "Interest", t.interest],
    ["", "Account fees", -t.fees],
  ];
  return (
    <div className="space-y-6">
      <Card>
        <div className="grid gap-8 sm:grid-cols-2">
          <div>
            <h2 className="font-sans text-sm text-muted">Total value</h2>
            {t.value !== null ? (
              <p className="figures font-serif text-4xl">{money(t.value)}</p>
            ) : (
              <>
                <p className="font-serif text-3xl">Unavailable</p>
                <p>No price for {t.missing.join(", ")}. The rest adds up to {money(t.known_value)}.</p>
              </>
            )}
            {t.cash !== null && <p className="figures text-muted">Including {money(t.cash)} in cash</p>}
            {p.latest_day && (
              <p className="figures mt-2">
                {gain(p.latest_day.change)} {p.latest_day.percent !== null && <Change percent={p.latest_day.percent * 100} />}{" "}
                <span className="text-muted">on {calendarDate(p.latest_day.day)}</span>
              </p>
            )}
          </div>
          <dl className="figures space-y-1">
            <div className="flex items-center justify-between gap-4">
              <dt><Explain id="money_put_in">Money put in, less taken out</Explain></dt>
              <dd>{money(t.put_in)}</dd>
            </div>
            <div className="flex items-center justify-between gap-4 border-t border-line pt-1 font-semibold">
              <dt>Total gain or loss</dt>
              <dd>{t.gain === null ? "Unavailable" : gain(t.gain)}</dd>
            </div>
            {parts.map(([id, label, value]) => (
              <div key={label} className="flex items-center justify-between gap-4 text-sm text-muted">
                <dt>{id ? <Explain id={id}>{label}</Explain> : label}</dt>
                <dd>{value === null ? "Unavailable" : gain(value)}</dd>
              </div>
            ))}
            {t.trade_fees > 0 && <p className="text-sm text-muted">Trading fees of {money(t.trade_fees)} are already inside the gains.</p>}
          </dl>
        </div>
        <div className="mt-6 border-t border-line pt-4">{props.prices}</div>
      </Card>

      <Card title="How did it do?">
        <div className="grid gap-8 sm:grid-cols-2">
          <Return id="time_weighted" title="The investments" found={p.time} missing={p.time_missing} to={p.to} says="Time-weighted: ignores when you added money. Use this one to compare with a fund." />
          <Return id="money_weighted" title="Your own dollars" found={p.money} missing={p.money_missing} to={p.to} says="Money-weighted: includes the effect of when you added money." />
        </div>
        {p.waiting > 0 && (
          <p className="mt-4 text-sm text-muted">
            {p.waiting} {p.waiting === 1 ? "entry is" : "entries are"} newer than the latest price, so the returns and chart leave {p.waiting === 1 ? "it" : "them"} out for now.
          </p>
        )}
      </Card>

      {p.days.length > 1 && <ValueChart data={p} />}

      {risk?.ready && risk.health.length > 0 && <Health checks={checks} notCovered={risk.not_covered} />}
      {props.riskError && !risk && <Card title="Portfolio health"><p>Unavailable. <span className="text-muted">{props.riskError}</span></p></Card>}

      <Card title="Holdings">
        {view.holdings.length === 0 ? (
          <p className="text-muted">You hold no shares in this portfolio.</p>
        ) : (
          <Grid
            label="Holdings"
            corner="Holding"
            columns={["Value", "Share of total", "Gain or loss", "Shares", "Price", "Cost per share", "Outlook"]}
            rows={view.holdings.map((h) => ({
              head: (
                <button type="button" onClick={() => setOpen(h.security_id)} className="min-h-11 text-left" aria-label={`${h.ticker}, ${h.name}. See details`}>
                  <span className="block font-medium underline underline-offset-4">{h.ticker}</span>
                  <span className="block max-w-28 truncate text-sm text-muted sm:max-w-52">{h.name}</span>
                </button>
              ),
              cells: [
                h.value === null ? "Unavailable" : money(h.value),
                h.weight === null ? "–" : percent(h.weight),
                h.gain === null ? "–" : (
                  <span key="g">{gain(h.gain)}{h.gain_percent !== null && <span className="block text-sm"><Change percent={h.gain_percent * 100} /></span>}</span>
                ),
                shares(h.shares),
                h.price === null ? "Unavailable" : (
                  <span key="p">
                    {money(h.price.value)}
                    <span className="block text-sm text-muted">{calendarDate(h.price.day)}</span>
                    {h.price.source === "Typed by you" ? <Badge>Typed by you</Badge> : h.old_price && <Badge tone="warn">Old price</Badge>}
                  </span>
                ),
                money(h.average_cost),
                <Rating key="r" h={h} ratings={ratings} error={props.ratingsError} />,
              ],
            }))}
          />
        )}
        <p className="mt-4 text-sm text-muted">Downloaded prices are end-of-day closes from Alpaca. Not for tax returns: your broker may count sold shares differently. The outlook comes from fixed rules that did not reliably beat owning everything on past data.</p>
        {view.sold.length > 0 && (
          <details className="mt-2">
            <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Sold completely ({view.sold.length})</summary>
            <Grid label="Sold completely" corner="Holding" columns={["Gain or loss on sales", "Dividends"]} rows={view.sold.map((s) => ({ head: s.ticker, cells: [gain(s.realized), money(s.dividends)] }))} />
          </details>
        )}
      </Card>

      {view.notes.length > 0 && (
        <Card title="Worth checking">
          <ul className="space-y-3">
            {view.notes.map((n) => (
              <li key={n.text} className="flex flex-wrap items-start gap-3 sm:flex-nowrap">
                <Badge tone={n.tone === "warn" ? "warn" : "neutral"}>{n.tone === "warn" ? "Check" : "Note"}</Badge>
                <span>{n.text}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {holding && <HoldingDialog portfolio={view.portfolio.id} h={holding} onClose={() => setOpen(null)} onChange={props.onChange} />}
    </div>
  );
}
