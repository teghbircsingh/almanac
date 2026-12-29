import { ExternalLink } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { Link } from "react-router";
import { type FundReport, type HeldCompany, type LookGroup, type LookMeasures, type OverlapData, type OverlapReady, request, type SharedPartner, type TryResult, useApi } from "../api";
import { field } from "../components/data";
import { Explain } from "../components/Explain";
import { Grid } from "../components/Tables";
import { Badge, Button, Card, Loading, Problem } from "../components/ui";
import { LinkDialog } from "../connections/LinkDialog";
import { calendarDate, percent } from "../format";
import { money } from "./words";

const two = (value: number) => value.toFixed(2).replace("-", "−");
const link = "underline underline-offset-4";
/** Shares under 0.05% would read as 0.0%. */
const part = (value: number) => (value > 0 && value < 0.0005 ? "under 0.1%" : percent(value));

function Source({ report }: { report: FundReport }) {
  return (
    <>
      Holdings on {calendarDate(report.period_end)},{" "}
      <a href={report.url} target="_blank" rel="noreferrer" className={`inline-flex items-center gap-1 ${link}`}>
        filed {calendarDate(report.filed_on)}
        <ExternalLink size={13} aria-hidden />
        <span className="sr-only">(opens sec.gov)</span>
      </a>
    </>
  );
}

function Funds({ data, busy, onOpen, status }: { data: OverlapReady; busy: boolean; onOpen: () => void; status: ReactNode }) {
  const others = data.holdings.filter((h) => h.state !== "company");
  return (
    <Card title="Inside your funds" aside={data.closed.length ? `${data.closed.length} not opened` : undefined}>
      {others.length === 0 ? (
        <p>Every holding is a single company, so there is no fund to open.</p>
      ) : (
        <ul className="divide-y divide-line">
          {others.map((h) => (
            <li key={h.ticker} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
              <div className="min-w-0">
                <span className="font-medium">{h.ticker}</span> {h.report && <span>{h.report.name}</span>}
                <p className="text-sm text-muted">
                  {h.report ? (
                    <><Source report={h.report} />. {h.report.shares.toLocaleString("en-US")} share positions.</>
                  ) : (
                    h.problem ?? "Not opened yet. It may be a fund, or a company you have not downloaded."
                  )}
                </p>
                {h.report?.old && <p className="text-sm text-gold">This list is more than six months old. Look for a newer one.</p>}
              </div>
              <span className="figures">{percent(h.weight)} of your portfolio</span>
            </li>
          ))}
        </ul>
      )}
      {others.length > 0 && (
        <div className="mt-2 flex flex-wrap items-center gap-4 border-t border-line pt-4">
          <Button tone={data.closed.length ? "primary" : "quiet"} disabled={busy} onClick={onOpen}>
            {busy ? "Working…" : data.closed.length ? "Look inside your funds" : "Check for newer reports"}
          </Button>
          <p className="min-w-0 basis-64 grow text-sm text-muted">
            Free, from the SEC. This tells the SEC which tickers you look up, and your contact email, never your shares or amounts.
            A large fund can take a minute.
          </p>
        </div>
      )}
      {status}
    </Card>
  );
}

/** Solid for shares you hold yourself, striped for the part inside funds. The words say it too. */
function Row({ c, widest }: { c: HeldCompany; widest: number }) {
  const wide = (value: number) => `${Math.max(0, (value / widest) * 100)}%`;
  const name = c.company_id ? <Link to={`/companies/${c.company_id}`} className={link}>{c.name}</Link> : c.name;
  return (
    <li className="py-2.5">
      <div className="flex items-baseline justify-between gap-4">
        <span className="min-w-0"><span className="font-medium">{name}</span> {c.ticker && <span className="text-muted">{c.ticker}</span>}</span>
        <span className="figures font-medium">{part(c.weight)}</span>
      </div>
      <div aria-hidden className="mt-1 flex h-2.5 overflow-hidden rounded-full bg-ivory">
        <div className="bg-accent" style={{ width: wide(c.direct) }} />
        <div className="striped" style={{ width: wide(c.weight - c.direct) }} />
      </div>
      <p className="mt-1 text-sm text-muted">
        {c.routes.map((r) => (r.fund ? `${part(r.weight)} through ${r.ticker}` : `${part(r.weight)} held directly${r.ticker === c.ticker ? "" : ` as ${r.ticker}`}`)).join(", ")}
        {!c.matched && ". Name not matched to a listed company"}
      </p>
    </li>
  );
}

function Companies({ data }: { data: OverlapReady }) {
  const [all, setAll] = useState(false);
  const shown = all ? data.companies : data.companies.slice(0, 10);
  const rest = [...data.parts, ...(data.cash && Math.abs(data.cash) >= 0.0005 ? [{ id: "own", name: "Your own cash", weight: data.cash }] : [])];
  return (
    <Card title="What you really own" aside={data.opened ? "Funds opened up" : undefined}>
      {data.companies.length === 0 ? (
        <p>No company is known yet. Look inside your funds first.</p>
      ) : (
        <>
          <p className="text-lg">
            Your ten largest companies are {percent(data.top_ten)} of your portfolio
            {data.twice.count > 0 ? `, and ${percent(data.twice.weight)} is in ${data.twice.count === 1 ? "a company" : `${data.twice.count.toLocaleString("en-US")} companies`} you hold in more than one way.` : ". No company appears in two of your holdings."}
          </p>
          <p className="text-muted">
            {data.equal !== null
              ? <><Explain id="equal_holdings">Spread</Explain> about as well as {data.equal < 10 ? data.equal.toFixed(1) : Math.round(data.equal)} companies of equal size, out of {data.company_count.toLocaleString("en-US")} you hold.</>
              : "How well this is spread cannot be said until everything is opened."}
          </p>
          <h3 className="mt-4 font-medium"><Explain id="look_through">Largest companies, funds included</Explain></h3>
          <p className="flex flex-wrap gap-x-5 text-sm text-muted">
            <span className="inline-flex items-center gap-2"><span aria-hidden className="inline-block h-2.5 w-6 rounded-full bg-accent" />Held directly</span>
            <span className="inline-flex items-center gap-2"><span aria-hidden className="striped inline-block h-2.5 w-6 rounded-full" />Inside funds</span>
          </p>
          <ul aria-label="Largest companies" className="mt-1 divide-y divide-line">
            {shown.map((c) => <Row key={c.key} c={c} widest={Math.max(...data.companies.map((x) => x.weight))} />)}
          </ul>
          {data.companies.length > 10 && (
            <button type="button" className={`min-h-11 text-sm ${link}`} onClick={() => setAll(!all)}>
              {all ? "Show ten" : `Show ${data.companies.length}`}
            </button>
          )}
        </>
      )}
      {rest.length > 0 && (
        <p className="mt-3 border-t border-line pt-3 text-sm text-muted">
          Not in shares of companies: {rest.map((p) => `${p.name.toLowerCase()} ${percent(p.weight)}`).join(", ")}. Together with the companies this makes 100%.
        </p>
      )}
    </Card>
  );
}

function Pairs({ pairs }: { pairs: NonNullable<OverlapReady["pairs"]> }) {
  let top = { a: "", b: "", v: 0 };
  pairs.cells.forEach((row, i) => row.forEach((v, j) => { if (j < i && v > top.v) top = { a: pairs.tickers[j], b: pairs.tickers[i], v }; }));
  return (
    <Card title="How much of it is the same?">
      <p>
        {top.v >= 0.0005
          ? <>{top.a} and {top.b} have the most in common: {percent(top.v)} of each is invested in the same companies.</>
          : "None of your holdings share a company."}
      </p>
      <h3 className="mt-3 font-medium"><Explain id="fund_overlap">Overlap between holdings</Explain></h3>
      <Grid
        label="Overlap between holdings"
        corner="Holding"
        columns={pairs.tickers}
        rows={pairs.tickers.map((t, i) => ({
          head: t,
          cells: pairs.cells[i].map((v, j) =>
            i === j ? <span key={j} className="text-muted">–</span> : (
              <span key={j} className="relative -my-1 inline-block min-w-16 rounded-lg px-2 py-1">
                <span aria-hidden className="absolute inset-0 rounded-lg bg-gold" style={{ opacity: Math.min(0.45, v * 0.6) }} />
                <span className={`relative ${v >= 0.5 ? "font-semibold" : ""}`}>{part(v)}</span>
              </span>
            )),
        }))}
      />
      <p className="mt-3 text-sm text-muted">
        Darker means more in common, bold is half or more. For a single share beside a fund, it is that company's part of the fund.
        {pairs.left_out > 0 && ` The ${pairs.left_out} smallest are left out.`} A low number does not make two holdings independent.
      </p>
    </Card>
  );
}

const regions = new Intl.DisplayNames(["en"], { type: "region" });
function country(code: string) {
  try {
    return /^[A-Z]{2}$/.test(code) ? (regions.of(code) ?? code) : code;
  } catch {
    return code;
  }
}

function Groups({ label, groups, names = (n) => n }: { label: string; groups: LookGroup[]; names?: (name: string) => string }) {
  return (
    <ul aria-label={label} className="space-y-3">
      {groups.map((g) => (
        <li key={g.name}>
          <div className="flex items-baseline justify-between gap-4">
            <span className={g.known ? "" : "text-muted"}>{g.known ? names(g.name) : g.name}</span>
            <span className="figures font-medium">{part(g.weight)}</span>
          </div>
          <div aria-hidden className="mt-1 h-2 rounded-full bg-ivory">
            <div className={`h-2 rounded-full ${g.known ? "bg-accent" : "striped"}`} style={{ width: `${Math.max(0, Math.min(100, g.weight * 100))}%` }} />
          </div>
          {g.known && <p className="mt-1 text-sm text-muted">{g.companies.map((c) => `${c.name} ${part(c.weight)}`).join(", ")}</p>}
        </li>
      ))}
    </ul>
  );
}

function Industries({ data, busy, onFind }: { data: OverlapReady; busy: boolean; onFind: () => void }) {
  const known = data.countries.filter((c) => c.known);
  const { count, weight } = data.to_look_up;
  return (
    <Card title="Which businesses and places?">
      <div className="grid gap-8 lg:grid-cols-2">
        <div>
          <h3 className="mb-3 font-medium"><Explain id="sector_split">By sector</Explain></h3>
          <Groups label="By sector, funds opened up" groups={data.sectors} />
        </div>
        <div className="space-y-6">
          {data.industries.length > 0 && (
            <div>
              <h3 className="mb-3 font-medium">Largest industries</h3>
              <Groups label="Largest industries" groups={data.industries.slice(0, 5)} />
            </div>
          )}
          {known.length > 0 && (
            <div>
              <h3 className="font-medium">Country of the company</h3>
              <p className="mb-3 text-sm text-muted">As the fund reports state it. It does not say where a company earns its sales.</p>
              <p>{known.slice(0, 6).map((c) => `${country(c.name)} ${part(c.weight)}`).join(", ")}.</p>
            </div>
          )}
        </div>
      </div>
      {count > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-4 border-t border-line pt-4">
          <Button tone="quiet" disabled={busy} onClick={onFind}>{busy ? "Working…" : "Look up industries"}</Button>
          <p className="min-w-0 basis-64 grow text-sm text-muted">
            The industry of {count.toLocaleString("en-US")} companies inside your funds, {part(weight)} of your portfolio, has not been looked up. This asks the SEC
            about the {Math.min(40, count)} largest and takes up to a minute. Press it again for more.
          </p>
        </div>
      )}
    </Card>
  );
}

const ROLE = { supplier: "supplies", customer: "buys from" } as const;

function Partners({ shared, onLink }: { shared: SharedPartner[]; onLink: (key: string) => void }) {
  return (
    <ul className="divide-y divide-line">
      {shared.map((s) => (
        <li key={`${s.role} ${s.key}`} className="py-3">
          <div className="flex flex-wrap items-baseline justify-between gap-x-6">
            <p><span className="font-medium">{s.name}</span> {ROLE[s.role]} {s.companies.length} of your companies{s.held !== null && `. It is itself ${part(s.held)} of your portfolio`}</p>
            <p className="figures">They are {percent(s.weight)} of your portfolio</p>
          </div>
          <ul className="mt-1 flex flex-wrap gap-2">
            {s.companies.map((c) => (
              <li key={c.key}>
                <button type="button" className="min-h-11 rounded-xl border border-control bg-card px-3 text-left hover:bg-ivory" onClick={() => onLink(c.link)}>
                  {c.name} <span className="figures text-sm text-muted">{part(c.weight)}</span>
                  <span className="sr-only">: see the document behind this</span>
                </button>
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}

function Shared({ data }: { data: OverlapReady }) {
  const [open, setOpen] = useState<string | null>(null);
  const { theme } = data;
  return (
    <Card title="Who do your companies depend on?">
      {theme.companies.length === 0 ? (
        <p>None of your companies is on the connections map, so shared customers and suppliers are not known.</p>
      ) : (
        <>
          <p>
            <span className="font-medium">Theme: {theme.name}.</span> {percent(theme.weight)} of your portfolio is in {theme.companies.length} {theme.companies.length === 1 ? "company" : "companies"} of
            this group: {theme.companies.slice(0, 6).map((c) => `${c.name} ${part(c.weight)}`).join(", ")}{theme.companies.length > 6 && " and others"}.
          </p>
          <h3 className="mt-4 font-medium"><Explain id="shared_dependency">Shared customers and suppliers</Explain></h3>
          {data.shared.length ? (
            <>
              <p className="text-sm text-muted">Select a company to read the document that shows the connection.</p>
              <Partners shared={data.shared} onLink={setOpen} />
            </>
          ) : (
            <p>No supplier or customer that two of your companies share was found in the filings read so far.</p>
          )}
        </>
      )}
      <p className="mt-3 text-sm text-muted">
        The map covers a small group of chip and AI companies. For the rest of your portfolio, {percent(Math.max(0, 1 - theme.weight - (data.cash ?? 0)))}, this is not known. <Link to="/connections?view=portfolio" className={link}>See this part of your portfolio on the map</Link>
      </p>
      {open && <LinkDialog set={data.map} id={open} onClose={() => setOpen(null)} />}
    </Card>
  );
}

const TONE = { more: "warn", less: "good", mixed: "warn", same: "neutral", unknown: "neutral" } as const;

function BeforeAfter({ found }: { found: Extract<TryResult, { ready: true }> }) {
  const row = (head: string, read: (m: LookMeasures) => ReactNode) => ({ head, cells: [read(found.before), read(found.after)] });
  const named = (x: { name: string; weight: number } | null) => (x ? <>{percent(x.weight)}<span className="block text-sm whitespace-normal text-muted">{x.name}</span></> : "Not known");
  return (
    <Grid
      label="Before and after"
      corner="Share of your portfolio"
      columns={["Now", "After"]}
      rows={[
        row("Largest company", (m) => named(m.largest)),
        row("Ten largest companies", (m) => percent(m.top_ten)),
        row("Largest known sector", (m) => named(m.sector)),
        row("Sector not known", (m) => percent(m.sector_unknown)),
        row("AI chips and data centers", (m) => percent(m.theme)),
        row("Spread like this many equal companies", (m) => (m.equal === null ? "Not known" : m.equal.toFixed(1))),
      ]}
    />
  );
}

function Try({ portfolio, tracksCash }: { portfolio: number; tracksCash: boolean }) {
  const [found, setFound] = useState<TryResult | null>(null);
  const [asked, setAsked] = useState<{ ticker: string; amount: string; new_money: boolean } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);

  async function run(work: () => Promise<TryResult>) {
    setBusy(true);
    setProblem(null);
    try {
      setFound(await work());
    } catch (error) {
      setFound(null);
      setProblem((error as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const calculate = (body: NonNullable<typeof asked>) => request<TryResult>(`portfolios/${portfolio}/overlap/try`, "POST", { ...body, amount: Number(body.amount) });
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = { ticker: String(form.get("ticker")).trim(), amount: String(form.get("amount")).replace(/[$,\s]/g, ""), new_money: form.get("from") !== "cash" };
    if (!(Number(body.amount) > 0)) {
      setFound(null);
      setProblem("Enter an amount above zero.");
      return;
    }
    setAsked(body);
    void run(() => calculate(body));
  }
  async function openFirst() {
    if (!asked) return;
    await run(async () => {
      const { problems } = await request<{ problems: string[] }>(`portfolios/${portfolio}/overlap/funds`, "POST", { ticker: asked.ticker });
      if (problems.length) throw new Error(problems.join(" "));
      return calculate(asked);
    });
  }
  return (
    <Card title="Try adding something" aside="Nothing is bought or saved">
      <form onSubmit={submit} className="flex flex-wrap items-end gap-4">
        <label className="block w-36 font-medium">Ticker<input name="ticker" className={field} required maxLength={12} autoComplete="off" spellCheck={false} /></label>
        <label className="block w-40 font-medium">Amount in dollars<input name="amount" className={field} required inputMode="decimal" autoComplete="off" /></label>
        {tracksCash && (
          <label className="block w-52 font-medium">
            Paid with
            <select name="from" className={field}><option value="new">New money</option><option value="cash">Cash in this portfolio</option></select>
          </label>
        )}
        <Button type="submit" disabled={busy}>{busy ? "Working…" : "Show the change"}</Button>
      </form>
      {problem && <p role="alert" className="mt-3 text-negative">{problem}</p>}
      {found && !found.ready && (
        <div role="status" className="mt-4 flex flex-wrap items-center gap-4">
          <p>{found.missing}</p>
          {found.can_open && <Button tone="quiet" disabled={busy} onClick={openFirst}>Look it up at the SEC</Button>}
        </div>
      )}
      {found?.ready && (
        <div className="mt-5 space-y-4 border-t border-line pt-4">
          <div role="status">
            <Badge tone={TONE[found.verdict.id]}>{found.verdict.label}</Badge>
            <p className="mt-2 text-lg">{money(found.amount)} in {found.name} would be {percent(found.weight)} of your portfolio.</p>
            <p>{found.verdict.text}</p>
          </div>
          <ul className="list-disc space-y-1 pl-5">
            {found.already.share >= 0.0005 && <li>{percent(found.already.share)} of it would go into companies you already hold, directly or through funds.</li>}
            {found.already.new >= 0.0005 && <li>{percent(found.already.new)} would go into {found.already.new_count === 1 ? "a company" : `${found.already.new_count.toLocaleString("en-US")} companies`} new to you{found.new_sectors.length > 0 && `, with sectors you do not have yet: ${found.new_sectors.join(", ")}`}.</li>}
            {found.already.rest >= 0.005 && <li>{percent(found.already.rest)} of it is not in shares of companies.</li>}
            {found.moves.length > 0 && <li>Past year, moving together (1 is always): {found.moves.map((m) => `${m.ticker} ${two(m.value)}`).join(", ")}. A low number is no protection by itself; it can change quickly.</li>}
          </ul>
          <BeforeAfter found={found} />
          {found.shared.length > 0 && (
            <div>
              <h3 className="font-medium">What it would share with your companies</h3>
              <Partners shared={found.shared} onLink={setOpen} />
            </div>
          )}
          <p className="text-sm text-muted">
            {found.report && <><Source report={found.report} />. </>}
            This compares concentration only. It says nothing about whether it is a good investment.
          </p>
          {open && <LinkDialog set={found.map} id={open} onClose={() => setOpen(null)} />}
        </div>
      )}
    </Card>
  );
}

/** Do holdings that look different depend on the same companies? */
export function SameBet({ portfolio, tracksCash, onOpened }: { portfolio: number; tracksCash: boolean; onOpened: () => Promise<void> }) {
  const { data, error, reload, setData } = useApi<OverlapData>(`portfolios/${portfolio}/overlap`);
  const [busy, setBusy] = useState<"funds" | "industries" | null>(null);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  async function get(what: "funds" | "industries") {
    setBusy(what);
    setMessage(null);
    try {
      const found = await request<{ problems?: string[]; view: OverlapData }>(`portfolios/${portfolio}/overlap/${what}`, "POST", what === "funds" ? {} : undefined);
      setData(found.view);
      void onOpened();
      setMessage(found.problems?.length ? { ok: false, text: found.problems.join(" ") } : { ok: true, text: what === "funds" ? "Your funds are up to date." : "Industries added." });
    } catch (problem) {
      setMessage({ ok: false, text: (problem as Error).message });
    } finally {
      setBusy(null);
    }
  }
  if (!data) return error ? <Problem message={error} onRetry={reload} /> : <Loading label="Comparing your holdings…" />;
  if (!data.ready) return <Card title="Same bet?"><p>Unavailable. <span className="text-muted">{data.missing}</span></p></Card>;
  const status = <p role="status" className={message?.ok ? "text-positive" : "text-negative"}>{message?.text}</p>;
  return (
    <div className="space-y-6">
      <p className="max-w-3xl text-muted">Several holdings can be one bet with different names. This opens your funds, counts each company once, and looks for suppliers and customers they share.</p>
      <Funds data={data} busy={!!busy} onOpen={() => get("funds")} status={status} />
      <Companies data={data} />
      {data.pairs && <Pairs pairs={data.pairs} />}
      {data.companies.length > 0 && <Industries data={data} busy={!!busy} onFind={() => get("industries")} />}
      <Shared data={data} />
      <Try portfolio={portfolio} tracksCash={tracksCash} />
      <Card title="What this cannot see">
        <ul className="list-disc space-y-1 pl-5 text-muted">{data.limits.map((text) => <li key={text}>{text}</li>)}</ul>
      </Card>
    </div>
  );
}
