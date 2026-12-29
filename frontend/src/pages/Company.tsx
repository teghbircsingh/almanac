import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { type Company as Loaded, type Metric, type Overview, type Prices, request, type ThesisRow, useApi } from "../api";
import { Drivers } from "../components/Drivers";
import { Explain, ExplainProvider, useEntry } from "../components/Explain";
import { MoneyFlow } from "../components/MoneyFlow";
import { Outlook } from "../components/Outlook";
import { PriceChart } from "../components/PriceChart";
import { Statements } from "../components/Statements";
import { Summary } from "../components/Summary";
import { Button, Card, Change, Loading, Page, Problem } from "../components/ui";
import { Valuation } from "../components/Valuation";
import { Warnings } from "../components/Warnings";
import { bigMoney, calendarDate, dateTime, metricValue, price } from "../format";
import { ThesisList } from "./Research";

function Row({ metric, currency }: { metric: Metric; currency: string | null }) {
  const title = useEntry(metric.id)?.title ?? metric.id.replaceAll("_", " ");
  const now = metric.history[0];
  return (
    <tr>
      <th scope="row" className="sticky left-0 min-w-32 bg-card sm:min-w-52 pr-4 text-left font-normal">
        <Explain id={metric.id}>{title}</Explain>
      </th>
      {now?.value == null && metric.history.every((h) => h.value === null) ? (
        <td colSpan={metric.history.length} className="py-3 text-left text-sm text-muted">
          Unavailable. {now?.missing}
        </td>
      ) : (
        metric.history.map((h, i) => (
          <td key={h.end} className={`whitespace-nowrap pl-4 ${i === 0 ? "font-medium" : ""}`}>
            {h.value === null ? (
              <span className="text-sm text-muted" title={h.missing ?? undefined}>
                Unavailable
                <span className="sr-only">. {h.missing}</span>
              </span>
            ) : (
              metricValue(h.value, metric.unit, currency)
            )}
          </td>
        ))
      )}
    </tr>
  );
}

function KeyFigures({ company }: { company: Overview }) {
  const years = company.metrics[0]?.history ?? [];
  const filed = company.metrics.map((m) => m.filed_on).filter((d) => d !== null).sort().at(-1);
  return (
    <Card title="Key figures" aside="Calculated by Almanac">
      <p className="-mt-2 mb-3 text-muted">
        Worked out from yearly SEC filings{filed && `, last updated by one from ${calendarDate(filed)}`}. Every
        figure behind them is under{" "}
        <Link to="?tab=financials" className="underline underline-offset-4">
          Financials
        </Link>
        .
      </p>
      {years.length === 0 ? (
        <p>Unavailable. The SEC's data has no usable yearly statements.</p>
      ) : (
        <div className="-mx-6 overflow-x-auto px-6" tabIndex={0} role="region" aria-label="Key figures">
          <table className="figures w-full text-right">
            <thead>
              <tr className="border-b border-line text-sm text-muted">
                <th className="sticky left-0 bg-card py-2 text-left font-medium">Year ended</th>
                {years.map((y) => (
                  <th key={y.end} scope="col" className="whitespace-nowrap pl-4 font-medium">
                    {calendarDate(y.end)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {company.metrics.map((m) => (
                <Row key={m.id} metric={m} currency={company.currency} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

function Headline({ company }: { company: Overview }) {
  const cap = company.market_cap;
  return (
    <dl className="grid gap-x-12 gap-y-6 sm:grid-cols-2">
      <div>
        <dt className="flex min-h-11 items-center text-sm text-muted">Last closing price</dt>
        {company.price ? (
          <>
            <dd className="figures flex flex-wrap items-baseline gap-x-3">
              <span className="font-serif text-4xl">{price(company.price.close)}</span>
              {company.price.change !== null && <Change percent={company.price.change * 100} />}
            </dd>
            <dd className="text-sm text-muted">
              {calendarDate(company.price.day)}, from Alpaca. End of day, not live.
              {company.price.previous_day && ` Change since ${calendarDate(company.price.previous_day)}.`}
            </dd>
          </>
        ) : (
          <dd>Unavailable. Add Alpaca keys in Settings, then check for updates.</dd>
        )}
      </div>
      <div>
        <dt className="text-sm text-muted">
          <Explain id="market_cap">Market value</Explain>
        </dt>
        {cap.value !== null ? (
          <>
            <dd className="figures font-serif text-4xl">about {bigMoney(cap.value, "USD")}</dd>
            <dd className="text-sm text-muted">
              Calculated: that price × {((cap.shares ?? 0) / 1e6).toLocaleString("en-US", { maximumFractionDigits: 0 })}{" "}
              million diluted shares (average for the {cap.shares_period?.replace(/^./, (x) => x.toLowerCase())},
              filed{" "}
              {cap.shares_filed_on && calendarDate(cap.shares_filed_on)}). {cap.notes.join(" ")}
            </dd>
          </>
        ) : (
          <dd>Unavailable. {cap.missing}</dd>
        )}
      </div>
    </dl>
  );
}

function Update({ company, onDone }: { company: Overview; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function update() {
    setBusy(true);
    setMessage("");
    try {
      const result = await request<Loaded & { price_problem: string | null }>("companies", "POST", {
        ticker: company.ticker ?? String(company.cik),
      });
      setMessage(
        result.price_problem
          ? `Financials are up to date. Prices: ${result.price_problem}`
          : "Financials and prices are up to date.",
      );
      onDone();
    } catch (error) {
      setMessage((error as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="flex flex-wrap items-center gap-4">
      <Button tone="quiet" disabled={busy} onClick={update}>
        {busy ? "Checking…" : "Check for updates"}
      </Button>
      <p role="status" className="text-sm text-muted">
        {message ||
          (company.facts_updated_at &&
            `SEC data last changed on this Mac ${dateTime(company.facts_updated_at)}`)}
      </p>
    </div>
  );
}

/** Your own theses on this company. Without any, just the way to start one. */
function MyTheses({ company }: { company: Overview }) {
  const { data } = useApi<ThesisRow[]>(`theses?company_id=${company.id}`);
  return (
    <>
      {!!data?.length && (
        <Card title="Your theses">
          <ThesisList rows={data} />
        </Card>
      )}
      <p>
        <Link to={`/research?company=${company.id}`} className="underline underline-offset-4">
          Write down why you would own {company.name}, or not
        </Link>
      </p>
      {company.ticker && (
        <p>
          <Link to={`/research?tab=journal&kind=passed&ticker=${company.ticker}`} className="underline underline-offset-4">
            Decided not to buy? Keep it on your paper watchlist
          </Link>
        </p>
      )}
    </>
  );
}

function Tab({ to, current, children }: { to: string; current: boolean; children: string }) {
  const link = useRef<HTMLAnchorElement>(null);
  // On a phone the row of tabs is wider than the screen.
  useEffect(() => {
    const row = link.current?.parentElement;
    if (current && row) row.scrollLeft = link.current!.offsetLeft - row.offsetLeft - row.clientWidth / 3;
  }, [current]);
  return (
    <Link
      ref={link}
      to={to}
      preventScrollReset
      aria-current={current ? "page" : undefined}
      className={`inline-flex min-h-11 items-center border-b-2 ${
        current ? "border-accent font-semibold" : "border-transparent text-muted hover:text-ink"
      }`}
    >
      {children}
    </Link>
  );
}

const TABS = [
  ["overview", "Overview"],
  ["outlook", "Outlook"],
  ["summary", "Summary"],
  ["financials", "Financials"],
  ["money", "Money flow"],
  ["drivers", "Drivers"],
  ["valuation", "Valuation"],
] as const;

function CompanyPage({ id }: { id: string }) {
  const company = useApi<Overview>(`companies/${id}`);
  const prices = useApi<Prices>(`companies/${id}/prices`);
  const [search] = useSearchParams();
  const tab = search.get("tab") ?? "overview";
  const [version, setVersion] = useState(0);
  const c = company.data;

  if (!c) {
    return (
      <Page key="waiting" title="Company">
        {company.error ? (
          <>
            <Problem message={company.error} onRetry={company.reload} />
            <Link to="/companies" className="underline underline-offset-4">
              Search for a company
            </Link>
          </>
        ) : (
          <Loading label="Opening the company…" />
        )}
      </Page>
    );
  }
  return (
    <Page
      key="ready"
      title={c.name}
      intro={[c.ticker, c.exchange, c.industry].filter(Boolean).join(" · ")}
    >
      <div className="space-y-8">
        <Headline company={c} />
        <Update
          company={c}
          onDone={() => {
            void company.reload();
            void prices.reload();
            setVersion(version + 1);
          }}
        />
        <nav aria-label="Company sections" className="flex gap-6 overflow-x-auto whitespace-nowrap border-b border-line sm:gap-8">
          {TABS.map(([id, label]) => (
            <Tab key={id} to={id === "overview" ? "?" : `?tab=${id}`} current={tab === id}>
              {label}
            </Tab>
          ))}
        </nav>
        {tab === "financials" && (
          <Statements key={version} companyId={c.id} isFinancial={c.is_financial} />
        )}
        {tab === "outlook" && <Outlook key={version} companyId={c.id} />}
        {tab === "summary" && <Summary key={version} companyId={c.id} />}
        {tab === "valuation" && <Valuation key={version} companyId={c.id} />}
        {tab === "money" && <MoneyFlow key={version} companyId={c.id} />}
        {tab === "drivers" && <Drivers key={version} companyId={c.id} />}
        {!TABS.some(([id]) => id === tab && id !== "overview") && (
          <div className="space-y-6">
            {c.warnings.map((w) => (
              <p key={w} role="note" className="rounded-card border border-line bg-ivory px-5 py-4 text-gold">
                <b>Check this:</b> {w}
              </p>
            ))}
            {prices.error && !prices.data && <Problem message={prices.error} onRetry={prices.reload} />}
            {!prices.error && !prices.data && <Loading label="Loading prices…" />}
            {prices.data && prices.data.days.length > 1 && <PriceChart data={prices.data} />}
            {prices.data && prices.data.days.length <= 1 && (
              <Card title="Price history">
                <p>Unavailable. No price history has been downloaded for this company.</p>
              </Card>
            )}
            <Warnings key={version} companyId={c.id} />
            <KeyFigures company={c} />
            <MyTheses company={c} />
            {c.map_key && (
              <p>
                <Link to={`/connections?center=${c.map_key}`} className="underline underline-offset-4">
                  See who {c.name} depends on
                </Link>{" "}
                <span className="text-muted">on the Connections map.</span>
              </p>
            )}
            <p>
              <Link to="?tab=outlook" className="underline underline-offset-4">
                See the long-term and short-term outlook
              </Link>
            </p>
            <p>
              <Link to={`/compare?a=${c.id}`} className="underline underline-offset-4">
                Compare {c.name} with another company
              </Link>
            </p>
          </div>
        )}
      </div>
    </Page>
  );
}

export function Company() {
  const { id = "" } = useParams();
  return (
    <ExplainProvider>
      <CompanyPage key={id} id={id} />
    </ExplainProvider>
  );
}
