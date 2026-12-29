import { useState } from "react";
import { request, type SavedValuation, type Scenario, useApi, type Used, useCalculation, type ValuationResult, type ValueCell } from "../api";
import { bigMoney, calendarDate, dayOf, percent, price, worth } from "../format";
import { field } from "./data";
import { Explain, useEntry } from "./Explain";
import { NumberField } from "./Field";
import { Multiples } from "./Multiples";
import { Grid, SensitivityTable } from "./Tables";
import { Toggle } from "./Toggle";
import { Button, Card, Loading, Problem } from "./ui";

type Ready = Extract<ValuationResult, { problem: null }>;
type Changes = Record<string, unknown> & Partial<Record<Scenario, Record<string, number>>>;

const SCENARIOS: Scenario[] = ["bear", "base", "bull"];
const NAMES: Record<Scenario, string> = { bear: "Bear", base: "Base", bull: "Bull" };
export const FIELDS: Record<string, { label: string; help: string; min: number; max: number }> = {
  growth: { label: "Sales growth a year, years 1 to 5", help: "revenue_growth", min: -50, max: 100 },
  margin: { label: "Operating margin from year 5", help: "operating_margin", min: -100, max: 100 },
  roe: { label: "Return on equity, years 1 to 5", help: "return_on_equity", min: -100, max: 100 },
  final_roe: { label: "Return on equity from year 10", help: "final_roe", min: -100, max: 100 },
  discount_rate: { label: "Discount rate", help: "discount_rate", min: 3, max: 40 },
  terminal_growth: { label: "Growth after year 10", help: "terminal_growth", min: -5, max: 10 },
  tax_rate: { label: "Tax rate", help: "tax_rate", min: 0, max: 60 },
  reinvestment: { label: "Reinvestment, share of sales", help: "reinvestment", min: -100, max: 100 },
  final_reinvestment: { label: "Reinvestment from year 10, share of sales", help: "final_reinvestment", min: -100, max: 100 },
  payout: { label: "Payout, share of profit", help: "payout", min: 0, max: 200 },
};
const UNITS = {
  share: "Per US-traded share",
  equity: "For all owners together, because a value per share is unavailable",
  business: "For the whole business before debt, because the owners' part is unavailable",
};

function Cell({ cell, unit, currency }: { cell: ValueCell; unit: Ready["unit"]; currency: string | null }) {
  if (!cell || cell[unit] === null) return <span className="text-sm text-muted">Not possible</span>;
  return (
    <>
      <span className="block font-medium">{worth(cell[unit]!, unit, currency)}</span>
      {cell.above_price !== null && (
        <span className="block text-sm text-muted">{cell.above_price ? "above price" : "below price"}</span>
      )}
    </>
  );
}

function Worth({ v }: { v: Ready }) {
  return (
    <Card title="What it may be worth" aside="Estimate">
      <p className="-mt-2 mb-3 text-muted">
        {UNITS[v.unit]}. Three stories, each at three discount rates. No single box is the answer.
        {v.price && ` Last closing price: ${price(v.price.close)} on ${calendarDate(v.price.day)}.`}
      </p>
      <Grid
        label="Value by scenario and discount rate"
        corner="Scenario"
        columns={v.rates.map((r) => `${percent(r)} rate`)}
        rows={SCENARIOS.map((name) => ({
          head: name === "base" ? <Explain id="scenarios">{NAMES[name]}</Explain> : NAMES[name],
          cells: v.results[name].map((cell, i) => (
            <Cell key={v.rates[i]} cell={cell} unit={v.unit} currency={v.currency} />
          )),
        }))}
      />
      {v.price && v.unit === "share" && (
        <p className="mt-3 text-sm text-muted">
          “Below price” means buyers today expect more than that story, or accept a lower return. It
          does not mean they are wrong.
        </p>
      )}
    </Card>
  );
}

function Implied({ v }: { v: Ready }) {
  const r = v.reverse;
  return (
    <Card title="What today's price implies" aside="Estimate">
      {r.missing !== null ? (
        <p>Unavailable. {r.missing}</p>
      ) : (
        <div className="space-y-4">
          <p>
            {r.value === null ? (
              "Nothing in the range we search explains today's price with the base case assumptions."
            ) : r.solved_for === "growth" ? (
              <>
                To justify {v.price && price(v.price.close)}, sales would have to grow about{" "}
                <b>{percent(r.value)} a year</b> for five years, then slow to{" "}
                {percent(v.shared.terminal_growth)} by year ten.
                {r.revenue_in_ten_years !== null &&
                  ` That means yearly sales of ${bigMoney(r.revenue_in_ten_years, v.currency)} in ten years, against ${bigMoney(v.basis[0].value, v.currency)} now.`}
              </>
            ) : (
              <>
                To justify {v.price && price(v.price.close)}, return on equity would have to stay near{" "}
                <b>{percent(r.value)}</b> for good.
              </>
            )}
          </p>
          <Explain id={r.solved_for === "growth" ? "reverse_dcf" : "residual_income"}>How this works</Explain>
          {r.past.length > 0 && (
            <div>
              <h3 className="font-medium">
                {r.solved_for === "growth" ? "What sales growth has been" : "What return on equity has been"}
              </h3>
              <ul className="figures flex flex-wrap gap-x-8">
                {r.past.map((p) => (
                  <li key={p.label}>
                    <span className="text-muted">{p.label}:</span> {percent(p.value)}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <Grid
            label="What the price implies under other assumptions"
            corner={r.margins ? "Operating margin" : "Assumption"}
            columns={r.rates.map((x) => `${percent(x)} rate`)}
            rows={r.cells.map((row, i) => ({
              head: r.margins ? percent(r.margins[i]) : "Return on equity needed",
              cells: row.map((x) => (x === null ? "None found" : `${percent(x)}${r.margins ? " growth" : ""}`)),
            }))}
          />
          <div>
            <h3 className="font-medium">
              <Explain id="implied_return">Yearly return if a scenario came true</Explain>
            </h3>
            <ul className="figures flex flex-wrap gap-x-8">
              {SCENARIOS.map((name) => (
                <li key={name}>
                  <span className="text-muted">{NAMES[name]}:</span>{" "}
                  {r.returns[name] === null ? "none found" : percent(r.returns[name]!)}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </Card>
  );
}

function Source({ row }: { row: Used }) {
  if (row.yours) return <b className="font-semibold">Entered by you</b>;
  return (
    <div className="ml-auto min-w-56 max-w-sm whitespace-normal text-sm text-muted">
      {row.period}
      {row.filed_on && `, filed ${calendarDate(row.filed_on)}`}
      {row.url && (
        <>
          {" "}
          <a href={row.url} target="_blank" rel="noreferrer" className="underline underline-offset-4">
            Open filing
          </a>
        </>
      )}
      {row.method && <span className="block">{row.method}</span>}
    </div>
  );
}

function Named({ id }: { id: string }) {
  return <Explain id={id}>{useEntry(id)?.title ?? id.replaceAll("_", " ")}</Explain>;
}

function Inputs({ v }: { v: Ready }) {
  const shares = v.shares;
  return (
    <Card title="Figures used">
      <Grid
        label="Figures used"
        corner="Figure"
        columns={["Amount", "Source"]}
        rows={[
          ...v.basis.map((b) => ({
            head: <Named id={b.id} />,
            cells: [bigMoney(b.value, v.currency), <Source key="s" row={b} />],
          })),
          ...v.bridge.map((b) => ({
            head: <Named id={b.id} />,
            cells: [
              `${b.sign < 0 ? "minus" : "plus"} ${bigMoney(b.value, v.currency)}`,
              <Source key="s" row={b} />,
            ],
          })),
          ...(shares
            ? [{
                head: <Named id="shares_diluted" />,
                cells: [
                  `${(shares.value / 1e6).toLocaleString("en-US", { maximumFractionDigits: 0 })} million`,
                  <Source key="s" row={shares} />,
                ],
              }]
            : []),
        ]}
      />
    </Card>
  );
}

function YearTable({ v }: { v: Ready }) {
  const rows: [string, string, "money" | "percent"][] =
    v.method === "dcf"
      ? [["growth", "Sales growth", "percent"], ["revenue", "Revenue", "money"], ["operating_income", "Operating income", "money"], ["tax", "Tax", "money"], ["reinvested", "Reinvested", "money"], ["cash_flow", "Free cash flow", "money"], ["present_value", "Worth today", "money"]]
      : [["roe", "Return on equity", "percent"], ["opening_book", "Opening equity", "money"], ["profit", "Net income", "money"], ["required", "Return owners require", "money"], ["residual", "Residual income", "money"], ["present_value", "Worth today", "money"]];
  return (
    <details>
      <summary className="min-h-11 cursor-pointer py-2.5 underline underline-offset-4">
        Show the base case year by year
      </summary>
      <Grid
        label="Base case year by year"
        corner="Year"
        columns={v.years.map((y) => y.year)}
        rows={rows.map(([key, label, unit]) => ({
          head: label,
          cells: v.years.map((y) => (unit === "percent" ? percent(y[key]) : bigMoney(y[key], v.currency))),
        }))}
      />
    </details>
  );
}

const SHORT: Record<string, string> = {
  growth: "Sales growth",
  margin: "Margin",
  roe: "Early return",
  final_roe: "Later return",
  terminal_growth: "Final growth",
};

/** The newest saved set is loaded first, so your work is still here next time. */
export function Valuation({ companyId }: { companyId: number }) {
  const saved = useApi<SavedValuation[]>(`companies/${companyId}/valuations`);
  if (!saved.data && !saved.error) return <Loading label="Loading your saved assumptions…" />;
  return (
    <Assumed
      companyId={companyId}
      sets={saved.data ?? []}
      problem={saved.data ? null : saved.error}
      onSets={saved.setData}
    />
  );
}

function SavedSets(props: {
  companyId: number;
  sets: SavedValuation[];
  problem: string | null;
  changes: Changes;
  loaded: number | null;
  onSets: (sets: SavedValuation[]) => void;
  onLoad: (set: SavedValuation | null) => void;
}) {
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(
    props.problem ? { ok: false, text: `Saved assumptions could not be loaded. ${props.problem}` } : null,
  );
  const path = `companies/${props.companyId}/valuations`;
  async function run(act: () => Promise<SavedValuation[]>, done: (sets: SavedValuation[]) => void, text: string) {
    setBusy(true);
    try {
      const next = await act();
      props.onSets(next);
      done(next);
      setResult({ ok: true, text });
    } catch (error) {
      setResult({ ok: false, text: (error as Error).message });
    } finally {
      setBusy(false);
    }
  }
  const middle = (s: SavedValuation) => s.result.worth?.base[1] ?? null;
  return (
    <Card title="Your saved assumptions">
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          void run(
            () => request<SavedValuation[]>(path, "POST", { name: name.trim() || null, changes: props.changes }),
            (next) => {
              setName("");
              props.onLoad(next[0]);
            },
            "Saved. They load by themselves next time.",
          );
        }}
      >
        <label className="block min-w-0 flex-1 basis-56 font-medium">
          Name, if you like
          <input className={field} maxLength={60} autoComplete="off" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save my assumptions"}</Button>
      </form>
      <p role="status" className={result?.ok === false ? "mt-2 text-negative" : "mt-2 text-positive"}>{result?.text}</p>
      {props.sets.length > 0 && (
        <ul className="divide-y divide-line">
          {props.sets.map((s) => {
            const title = `${s.name ?? "Saved assumptions"}, ${dayOf(s.saved_at)}`;
            return (
              <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="font-medium wrap-anywhere">{title}{s.id === props.loaded && " (in use)"}</p>
                  <p className="figures text-sm text-muted">
                    {middle(s) !== null && s.result.unit
                      ? `Base case then: ${worth(middle(s)!, s.result.unit, s.result.currency)}${s.result.unit === "share" ? " a share" : ""}. `
                      : "No estimate then. "}
                    {s.result.price && `Price then: ${price(s.result.price.close)} on ${calendarDate(s.result.price.day)}.`}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button tone="quiet" aria-label={`Use ${title}`} disabled={busy} onClick={() => props.onLoad(s)}>Use</Button>
                  <Button
                    tone="quiet"
                    aria-label={`Delete ${title}`}
                    disabled={busy}
                    onClick={() => run(() => request<SavedValuation[]>(`${path}/${s.id}`, "DELETE"), () => s.id === props.loaded && props.onLoad(null), "Deleted. A thesis that used them keeps its own copy.")}
                  >
                    Delete
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      <p className="text-sm text-muted">
        Only what you changed is saved. The rest follows Almanac's starting values, which move with new reports. Other pages keep
        using the starting values.
      </p>
    </Card>
  );
}

function Assumed(props: { companyId: number; sets: SavedValuation[]; problem: string | null; onSets: (sets: SavedValuation[]) => void }) {
  const { companyId } = props;
  const [changes, setChanges] = useState<Changes>((props.sets[0]?.changes ?? {}) as Changes);
  const [loaded, setLoaded] = useState<number | null>(props.sets[0]?.id ?? null);
  const inUse = props.sets.find((s) => s.id === loaded);
  const same = inUse && JSON.stringify(inUse.changes) === JSON.stringify(changes);
  const [resets, setResets] = useState(0);
  const [table, setTable] = useState(0);
  const { data: v, error, busy, retry } = useCalculation<ValuationResult>(
    `companies/${companyId}/valuation`,
    changes,
  );
  if (!v) {
    return error ? <Problem message={error} onRetry={retry} /> : <Loading label="Working out the valuation…" />;
  }

  function set(key: string, value: unknown) {
    const { [key]: _, ...rest } = changes;
    setChanges(value === null ? rest : { ...rest, [key]: value });
  }
  function setCase(name: Scenario, key: string, value: number | null) {
    const { [key]: _, ...rest } = changes[name] ?? {};
    const next = value === null ? rest : { ...rest, [key]: value };
    set(name, Object.keys(next).length ? next : null);
  }
  const mine = (key: string) => changes[key] as number | undefined;

  return (
    <div className="space-y-6">
      <Card title="How to value this company">
        <p>{v.type_reason}</p>
        <label className="mt-4 flex flex-wrap items-center gap-3">
          Type of company
          <select
            value={v.type}
            onChange={(event) => {
              // Scenario fields differ by type, so only the figures the user entered are kept.
              const { bear: _a, base: _b, bull: _c, ...rest } = changes;
              setChanges({ ...rest, type: event.target.value });
              setTable(0);
            }}
            className="min-h-11 rounded-xl border border-control bg-card px-3"
          >
            {v.types.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label}
                {t.id === v.suggested_type ? " (suggested)" : ""}
              </option>
            ))}
          </select>
        </label>
      </Card>
      <p role="status" className="text-sm text-muted">
        {busy
          ? "Recalculating…"
          : inUse && same
            ? `Using the assumptions you saved on ${dayOf(inUse.saved_at)}.`
            : "Estimates from the assumptions below. Change any of them, then save them to keep them."}
      </p>
      {error && (
        <div role="alert" className="rounded-card border border-negative px-5 py-4 text-negative">
          {error} The results below are from before your last change.
        </div>
      )}
      {v.problem !== null ? (
        <Card title="No estimate">
          <p>{v.problem}</p>
        </Card>
      ) : (
        <>
          {v.warnings.length > 0 && (
            <div role="note" className="rounded-card border border-line bg-ivory px-5 py-4 text-gold">
              <b>Check this:</b>
              <ul className="list-disc space-y-1 pl-5">
                {v.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </div>
          )}
          <Worth v={v} />
          {v.runway && (
            <Card title="How long the cash lasts">
              <p>
                {v.runway.years === null ? (
                  v.runway.reason
                ) : (
                  <>
                    About <b>{v.runway.years.toFixed(1)} years</b>, if it keeps using{" "}
                    {bigMoney(v.runway.burn!, v.currency)} a year out of{" "}
                    {bigMoney(v.runway.cash!, v.currency)}. Spending figure: {v.runway.period}.
                  </>
                )}
              </p>
              <Explain id="cash_runway">What this leaves out</Explain>
            </Card>
          )}
          <Implied v={v} />
          <div key={`${resets} ${v.type}`}>
            <Card
              title="Assumptions"
              aside={
                Object.keys(changes).length > 0 && (
                  <Button
                    tone="quiet"
                    onClick={() => {
                      setChanges({});
                      setLoaded(null);
                      setResets(resets + 1);
                    }}
                  >
                    Undo my changes
                  </Button>
                )
              }
            >
              <div className="space-y-6">
                {Object.keys(v.scenarios.base).map((key) => (
                  <fieldset key={key}>
                    <legend>
                      <Explain id={FIELDS[key].help}>{FIELDS[key].label}</Explain>
                    </legend>
                    <div className="grid max-w-xl grid-cols-3 gap-4">
                      {SCENARIOS.map((name) => (
                        <div key={name}>
                          <p aria-hidden className="text-sm text-muted">
                            {NAMES[name]}
                          </p>
                          <NumberField
                            hideLabel
                            label={`${NAMES[name]}: ${FIELDS[key].label}`}
                            unit="%"
                            min={FIELDS[key].min}
                            max={FIELDS[key].max}
                            value={changes[name]?.[key] ?? v.scenarios[name][key]}
                            changed={changes[name]?.[key] !== undefined}
                            onChange={(x) => setCase(name, key, x)}
                          />
                        </div>
                      ))}
                    </div>
                    <p className="mt-1 text-sm text-muted">{v.how[key]}</p>
                  </fieldset>
                ))}
                <div className="grid gap-6 sm:grid-cols-2">
                  {Object.keys(FIELDS)
                    .filter((key) => key in v.shared)
                    .map((key) => (
                      <NumberField
                        key={key}
                        label={FIELDS[key].label}
                        help={FIELDS[key].help}
                        unit="%"
                        min={FIELDS[key].min}
                        max={FIELDS[key].max}
                        value={mine(key) ?? v.shared[key]}
                        changed={mine(key) !== undefined}
                        hint={v.how[key]}
                        onChange={(x) => set(key, x)}
                      />
                    ))}
                </div>
                <YearTable v={v} />
              </div>
            </Card>
          </div>
          <SavedSets
            companyId={companyId}
            sets={props.sets}
            problem={props.problem}
            changes={changes}
            loaded={same ? loaded : null}
            onSets={props.onSets}
            onLoad={(set) => {
              setLoaded(set?.id ?? null);
              if (!set) return;
              setChanges(set.changes as Changes);
              setTable(0);
              setResets(resets + 1);
            }}
          />
          <Card title="What matters most" aside="Estimate">
            <p className="-mt-2 text-muted">
              The base case with two assumptions changed at a time. The underlined value is your
              current base case.
            </p>
            <Explain id="sensitivity">How to read this</Explain>
            <Toggle
              label="Assumption to change"
              value={String(table)}
              options={v.sensitivities.map((s, i) => [String(i), SHORT[s.row]] as const)}
              onChange={(x) => setTable(Number(x))}
            />
            <SensitivityTable
              data={v.sensitivities[table]}
              corner={SHORT[v.sensitivities[table].row]}
              unit={v.unit}
              currency={v.currency}
            />
          </Card>
          <Inputs v={v} />
          <div key={`own ${resets}`}>
            <Card title="Figures you found yourself">
              <p className="-mt-2 mb-3 text-muted">
                If something above is missing, look it up in the latest report and enter it here. It
                is marked as yours. Leave a box empty to use the stored figure.
              </p>
              <div className="grid gap-6 sm:grid-cols-2">
                {v.method === "dcf" &&
                  ([["total_debt", "Total debt"], ["cash", "Cash and equivalents"], ["investments", "Investments, not counting cash"]] as const).map(
                    ([key, label]) => (
                      <NumberField
                        key={key}
                        label={label}
                        unit={`${v.currency} million`}
                        min={0}
                        max={1e8}
                        value={mine(key) === undefined ? null : mine(key)! / 1e6}
                        changed={mine(key) !== undefined}
                        onChange={(x) => set(key, x === null ? null : x * 1e6)}
                      />
                    ),
                  )}
                <NumberField
                  label="Diluted shares"
                  unit="million"
                  min={0.001}
                  max={1e7}
                  value={mine("shares") === undefined ? null : mine("shares")! / 1e6}
                  changed={mine("shares") !== undefined}
                  onChange={(x) => set("shares", x === null ? null : x * 1e6)}
                />
                <NumberField
                  label="Ordinary shares in one US-traded share"
                  unit="shares"
                  min={0.001}
                  max={1e5}
                  hint="Only for foreign companies."
                  value={mine("share_ratio") ?? null}
                  changed={mine("share_ratio") !== undefined}
                  onChange={(x) => set("share_ratio", x)}
                />
                {v.currency !== "USD" && (
                  <NumberField
                    label={`${v.currency} for one US dollar`}
                    unit={v.currency ?? ""}
                    min={0.0001}
                    max={1e5}
                    value={mine("exchange_rate") ?? null}
                    changed={mine("exchange_rate") !== undefined}
                    onChange={(x) => set("exchange_rate", x)}
                  />
                )}
              </div>
            </Card>
          </div>
        </>
      )}
      <Multiples companyId={companyId} />
    </div>
  );
}
