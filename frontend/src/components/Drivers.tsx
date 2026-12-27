import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { type DriverNode, type DriversData, useCalculation } from "../api";
import { bigMoney, calendarDate, percent, price, worth } from "../format";
import { Explain } from "./Explain";
import { NumberField } from "./Field";
import { Grid } from "./Tables";
import { Button, Card, Loading, Problem } from "./ui";
import { FIELDS } from "./Valuation";

type Profit = Extract<DriversData["profit"], { problem: null }>;
type Value = Extract<DriversData["value"], { problem: null }>;
type Numbers = Record<string, number>;
const link = "underline underline-offset-4";

function amount(value: number | null, unit: DriverNode["unit"], currency: string | null): string {
  if (value === null) return "Unavailable";
  if (unit === "shares") return `${(value / 1e6).toLocaleString("en-US", { maximumFractionDigits: 1 })} million`;
  if (unit === "money") return bigMoney(value, currency);
  return `${value < 0 ? "−" : ""}${currency === "USD" ? "$" : `${currency} `}${Math.abs(value).toFixed(2)}`;
}
const more = (text: string, value: number) => (value > 0 ? `+${text}` : text);

function Branch({ node, currency, depth }: { node: DriverNode; currency: string | null; depth: number }) {
  const [open, setOpen] = useState(depth < 2);
  const inside = node.children.length + node.ideas.length + node.customers.length > 0;
  const changed =
    node.was !== null && node.now !== null && Math.abs(node.now - node.was) > Math.abs(node.was) * 1e-6;
  return (
    <li>
      <div className="flex flex-wrap items-center gap-x-2 border-b border-line py-1">
        {inside ? (
          <button
            type="button"
            aria-expanded={open}
            aria-label={`What ${node.label.toLowerCase()} is made of`}
            onClick={() => setOpen(!open)}
            className="grid size-11 shrink-0 place-items-center rounded-full hover:bg-ivory"
          >
            {open ? <ChevronDown size={18} aria-hidden /> : <ChevronRight size={18} aria-hidden />}
          </button>
        ) : (
          <span className="w-11 shrink-0" />
        )}
        <span className={depth === 0 ? "font-semibold" : ""}>
          <Explain id={node.help}>
            {node.sign && <span className="figures text-muted">{node.sign} </span>}
            {node.label}
          </Explain>
        </span>
        <span className="figures ml-auto text-right">
          {changed && <span className="text-sm text-muted">was {amount(node.was, node.unit, currency)}, now </span>}
          <span className={changed || depth === 0 ? "font-semibold" : ""}>{amount(node.now, node.unit, currency)}</span>
        </span>
      </div>
      {open && inside && (
        <div className="ml-3 border-l border-line pl-2 sm:ml-5 sm:pl-3">
          {node.children.length > 0 && (
            <ul>
              {node.children.map((c) => (
                <Branch key={c.id} node={c} currency={currency} depth={depth + 1} />
              ))}
            </ul>
          )}
          {node.customers.length > 0 && (
            <div className="py-3 pl-3">
              <h4 className="text-sm font-medium">Large customers the company disclosed</h4>
              <ul className="text-sm">
                {node.customers.map((c) => (
                  <li key={c.name + c.url}>
                    {c.name}: <span className="figures">{c.share}%</span> of {c.of}.{" "}
                    <a href={c.url} target="_blank" rel="noreferrer" className={link}>
                      {c.document}, filed {calendarDate(c.filed_on)}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {node.ideas.length > 0 && (
            <div className="py-3 pl-3 text-sm">
              <h4 className="font-medium">What can move it</h4>
              <p className="text-muted">Ideas to look into. The SEC's data has no figures for these.</p>
              <ul className="mt-1 list-disc pl-5 text-muted">
                {node.ideas.map((i) => (
                  <li key={i.id}>
                    <span className="text-ink">{i.label}.</span> {i.text}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </li>
  );
}

// These start at zero because nothing is changed yet, not because the company reported a zero.
const HINTS: Record<string, string> = {
  sales_change: "0% keeps the real sales",
  share_change: "0% keeps the real number",
  fixed_overhead: "Your guess. 0% means that it all moves with sales",
};

function ProfitPart(props: {
  p: Profit;
  currency: string | null;
  mine: Numbers;
  resets: number;
  set: (id: string, value: number | null) => void;
  onReset: () => void;
}) {
  const { p, currency } = props;
  const top = Math.max(...p.effects.map((e) => Math.abs(e.effect)), 1);
  const tree = p.tree;
  return (
    <>
      <Card title="Last year's profit, with your numbers" aside="Not a forecast">
        <p className="-mt-2 mb-2 max-w-3xl text-muted">
          {p.label}. Change a number and Almanac repeats that year's sums with it. Everything you leave
          alone stays as it was.
        </p>
        <div key={props.resets} className="grid gap-x-8 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
          {p.inputs.map((i) => (
            <NumberField
              key={i.id}
              label={i.label}
              help={i.help}
              unit="%"
              min={i.low * 100}
              max={i.high * 100}
              value={props.mine[i.id] ?? i.start}
              changed={i.id in props.mine}
              hint={HINTS[i.id] ?? `Last year: ${percent(i.start)}`}
              onChange={(v) => props.set(i.id, v)}
            />
          ))}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-4">
          <p role="status" className="text-[17px]">{p.takeaway}</p>
          {Object.keys(props.mine).length > 0 && (
            <Button tone="quiet" onClick={props.onReset}>Back to the real year</Button>
          )}
        </div>
      </Card>
      <Card title="What the profit is made of" aside="Reported and calculated">
        <p className="-mt-2 mb-2 text-muted">
          Open a branch to go deeper. A sign before a name shows how it enters the sum.
        </p>
        <ul>
          <Branch node={tree} currency={currency} depth={0} />
        </ul>
        <p className="mt-3 text-sm text-muted">
          {sourceOf(tree)} <Explain id="driver_tree">How to use a driver tree</Explain>
        </p>
      </Card>
      <Card title="Which number matters most" aside="Net income">
        <p className="-mt-2 mb-3 text-muted">
          What a small change in each would have done to net income, all else the same.
        </p>
        <ul className="space-y-3">
          {p.effects.map((e) => (
            <li key={e.id} className="grid grid-cols-[1fr_auto] items-center gap-x-4 sm:grid-cols-[16rem_1fr_12rem]">
              <span>{e.label}</span>
              <span className="figures text-right sm:order-3">
                {more(bigMoney(e.effect, currency), e.effect)}
                {e.share !== null && <span className="text-muted"> ({more(percent(e.share), e.share)})</span>}
              </span>
              <span aria-hidden className="col-span-2 h-4 sm:order-2 sm:col-span-1">
                <span
                  className={`block h-4 min-w-[2px] rounded-[4px] ${e.effect < 0 ? "bg-gold-soft" : "bg-accent"}`}
                  style={{ width: `${(Math.abs(e.effect) / top) * 100}%` }}
                />
              </span>
            </li>
          ))}
        </ul>
      </Card>
    </>
  );
}

function sourceOf(tree: DriverNode): string {
  const dates: string[] = [];
  const visit = (n: DriverNode) => {
    if (n.filed_on) dates.push(n.filed_on);
    n.children.forEach(visit);
  };
  visit(tree);
  const last = dates.sort().at(-1);
  return `From the yearly SEC filing${last ? ` of ${calendarDate(last)}` : ""}. Each figure's own filing is on the Money flow and Financials tabs.`;
}

const WORTH = { share: "per share", equity: "for all owners together", business: "for the whole business, debt included" };

function ValuePart(props: {
  v: Value;
  mine: Numbers;
  resets: number;
  set: (id: string, value: number | null) => void;
  onReset: () => void;
}) {
  const { v } = props;
  const say = (x: number | null) =>
    x === null ? "Not possible" : v.unit === "share" ? (x < 0 ? "−" : "") + price(Math.abs(x)) : bigMoney(x, v.currency);
  const top = Math.max(...v.effects.flatMap((e) => [Math.abs(e.up ?? 0), Math.abs(e.down ?? 0)]), 1e-9);
  const total = (x: number | null) => (x === null ? "Unavailable" : worth(x, v.unit, v.currency));
  return (
    <Card title="What the estimated value is made of" aside="Estimate">
      <p className="-mt-2 mb-3 max-w-3xl text-muted">
        The base case of the Valuation tab. {v.takeaway}
      </p>
      <p className="figures flex flex-wrap items-baseline gap-x-3" role="status">
        <span className="font-serif text-3xl">{total(v.now)}</span>
        <span className="text-muted">
          {WORTH[v.unit]}
          {v.yours.length > 0 && `. It was ${total(v.was)} before your changes`}
          {v.price !== null && v.price_day && `. The share price was ${price(v.price)} on ${calendarDate(v.price_day)}`}.
        </span>
      </p>
      <div key={props.resets} className="mt-3 grid gap-x-8 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
        {v.inputs.map((i) => (
          <NumberField
            key={i.id}
            label={i.label}
            help={i.help}
            unit="%"
            min={FIELDS[i.id].min}
            max={FIELDS[i.id].max}
            value={props.mine[i.id] ?? i.start}
            changed={i.id in props.mine}
            hint={`Starts at ${percent(i.start)}`}
            onChange={(x) => props.set(i.id, x)}
          />
        ))}
      </div>
      {Object.keys(props.mine).length > 0 && (
        <div className="mt-3">
          <Button tone="quiet" onClick={props.onReset}>Back to the starting assumptions</Button>
        </div>
      )}
      <h3 className="mt-6 font-medium">What one small step in each does to the value</h3>
      <div className="mt-2">
        <Grid
          label="Effect of each assumption on the value"
          corner="Assumption"
          columns={["Step", "One step down", "One step up", <span key="s" className="sr-only">Size</span>]}
          rows={v.effects.map((e) => ({
            head: e.label,
            cells: [
              `${Number((e.step * 100).toFixed(1))} ${e.step === 0.01 ? "point" : "points"}`,
              e.down === null ? "Not possible" : more(say(e.down), e.down),
              e.up === null ? "Not possible" : more(say(e.up), e.up),
              <span key="b" aria-hidden className="block w-40">
                <span
                  className="block h-3 min-w-[2px] rounded-[4px] bg-accent"
                  style={{ width: `${(Math.max(Math.abs(e.up ?? 0), Math.abs(e.down ?? 0)) / top) * 100}%` }}
                />
              </span>,
            ],
          }))}
        />
      </div>
      {v.warnings.length > 0 && (
        <details className="mt-3">
          <summary className={`min-h-11 cursor-pointer py-2.5 ${link}`}>Weak spots in this estimate</summary>
          <ul className="list-disc space-y-1 pl-5 text-muted">
            {v.warnings.map((w) => <li key={w}>{w}</li>)}
          </ul>
        </details>
      )}
    </Card>
  );
}

const without = (all: Numbers, id: string, value: number | null): Numbers => {
  const { [id]: _, ...rest } = all;
  return value === null ? rest : { ...rest, [id]: value };
};
const CASE = ["growth", "margin", "roe", "final_roe"];

export function Drivers({ companyId }: { companyId: number }) {
  const [replay, setReplay] = useState<Numbers>({});
  const [value, setValue] = useState<Numbers>({});
  const [resets, setResets] = useState(0);
  const pick = (inCase: boolean) =>
    Object.fromEntries(Object.entries(value).filter(([k]) => CASE.includes(k) === inCase));
  const base = pick(true);
  const { data, error, busy, retry } = useCalculation<DriversData>(`companies/${companyId}/drivers`, {
    replay,
    value: { ...pick(false), ...(Object.keys(base).length ? { base } : {}) },
  });
  if (!data) {
    return error ? <Problem message={error} onRetry={retry} /> : <Loading label="Building the tree…" />;
  }
  const { profit, value: worthOf } = data;
  return (
    <div className="space-y-6">
      <p className="text-sm text-muted">
        {busy ? "Recalculating…" : "Changes are not saved."} In real life drivers move together: a price
        cut changes sales and margins at once.
      </p>
      {error && (
        <div role="alert" className="rounded-card border border-negative px-5 py-4 text-negative">
          {error} The results below are from before your last change.
        </div>
      )}
      {profit.problem !== null ? (
        <Card title="Last year's profit"><p>Unavailable. {profit.problem}</p></Card>
      ) : (
        <ProfitPart
          p={profit}
          currency={data.currency}
          mine={replay}
          resets={resets}
          set={(id, v) => setReplay((now) => without(now, id, v))}
          onReset={() => { setReplay({}); setResets(resets + 1); }}
        />
      )}
      {worthOf.problem !== null ? (
        <Card title="The estimated value"><p>Unavailable. {worthOf.problem}</p></Card>
      ) : (
        <ValuePart
          v={worthOf}
          mine={value}
          resets={resets}
          set={(id, v) => setValue((now) => without(now, id, v))}
          onReset={() => { setValue({}); setResets(resets + 1); }}
        />
      )}
    </div>
  );
}
