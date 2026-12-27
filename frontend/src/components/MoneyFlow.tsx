import { useState } from "react";
import { type FlowPart, type FlowStep, type MoneyFlowData, useApi } from "../api";
import { bigMoney, calendarDate } from "../format";
import { Dialog } from "./Dialog";
import { EntryText, Explain, useEntry } from "./Explain";
import { FigureSource } from "./Statements";
import { Grid } from "./Tables";
import { Card, Loading, Problem } from "./ui";
import { Waterfall } from "./Waterfall";

type Open = { part: "sales" | "cash"; id: string } | null;

/** 23.4567 gives $23.46, and −$23.46 below zero. */
function coins(value: number, currency: string | null, plus = false): string {
  const text = Math.abs(value).toFixed(2);
  const sign = Number(text) === 0 ? "" : value < 0 ? "−" : plus ? "+" : "";
  return `${sign}${currency === "USD" ? "$" : `${currency ?? ""} `}${text}`;
}
const signedMoney = (s: FlowStep, currency: string | null) =>
  `${s.kind === "change" && s.amount > 0 ? "+" : ""}${bigMoney(s.amount, currency)}`;

function StepDialog(props: {
  data: MoneyFlowData;
  step: FlowStep;
  part: "sales" | "cash";
  year: MoneyFlowData["years"][number];
  onClose: () => void;
}) {
  const { step, data, part, year } = props;
  const { currency } = data;
  const entry = useEntry(step.line ?? "remainder");
  const exact = (v: number) => bigMoney(v, currency);
  const sales = year.sales.steps[0];
  const before = data.years
    .map((y) => ({ label: y.label, step: y[part].steps.find((s) => s.id === step.id) }))
    .filter((y) => y.step);
  return (
    <Dialog title={step.label} onClose={props.onClose}>
      <p className="text-muted">{year.label}</p>
      <p className="figures">
        <span className="font-serif text-3xl">
          {part === "sales" ? coins(step.per_100!, currency) : signedMoney(step, currency)}
        </span>{" "}
        {part === "sales" && (
          <span className="text-muted">of each {currency === "USD" ? "$100" : `${currency} 100`} of sales</span>
        )}
      </p>
      {part === "sales" && step.id !== "revenue" && (
        <p className="figures rounded-xl bg-ivory px-4 py-3 text-sm">
          {exact(step.amount)} ÷ {exact(sales.amount)} of sales × 100 = {coins(step.per_100!, currency)}
        </p>
      )}
      {step.figure ? (
        <FigureSource figure={step.figure} raw={exact} />
      ) : (
        <p>
          <b className="font-semibold">Calculated by Almanac.</b> {step.method}.
        </p>
      )}
      {before.length > 1 && (
        <details>
          <summary className="min-h-11 cursor-pointer py-2.5 underline underline-offset-4">Earlier years</summary>
          <ul className="figures divide-y divide-line">
            {before.map((y) => (
              <li key={y.label} className="flex justify-between gap-4 py-1.5">
                <span className="text-muted">{y.label}</span>
                <span>
                  {signedMoney(y.step!, currency)}
                  {part === "sales" && ` (${coins(y.step!.per_100!, currency)})`}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {entry && (
        <div className="space-y-4 border-t border-line pt-4">
          <EntryText entry={entry} />
        </div>
      )}
    </Dialog>
  );
}

const newest = (part: FlowPart) =>
  part.steps.map((s) => s.figure?.filed_on).filter((d) => !!d).sort().at(-1);

function Source({ part }: { part: FlowPart }) {
  const filed = newest(part);
  return (
    <p className="mt-3 text-sm text-muted">
      From yearly SEC filings{filed && `, the newest filed ${calendarDate(filed)}`}. Select a step to
      see its filing and how it was worked out.
    </p>
  );
}

export function MoneyFlow({ companyId }: { companyId: number }) {
  const { data, error, reload } = useApi<MoneyFlowData>(`companies/${companyId}/money-flow`);
  const [end, setEnd] = useState<string | null>(null);
  const [open, setOpen] = useState<Open>(null);
  if (!data) {
    return error ? <Problem message={error} onRetry={reload} /> : <Loading label="Following the money…" />;
  }
  const year = data.years.find((y) => y.end === end) ?? data.years[0];
  if (!year) {
    return (
      <Card title="Money flow">
        <p>Unavailable. The SEC's data has no usable yearly statements.</p>
      </Card>
    );
  }
  const { currency } = data;
  const hundred = currency === "USD" ? "$100" : `${currency} 100`;
  const step = open && year[open.part].steps.find((s) => s.id === open.id);
  return (
    <div className="space-y-6">
      <label className="flex flex-wrap items-center gap-3">
        Year
        <select
          value={year.end}
          onChange={(e) => {
            setEnd(e.target.value);
            setOpen(null);
          }}
          className="min-h-11 rounded-xl border border-control bg-card px-3"
        >
          {data.years.map((y) => (
            <option key={y.end} value={y.end}>
              {y.label}
            </option>
          ))}
        </select>
      </label>
      {data.warnings.map((w) => (
        <p key={w} role="note" className="rounded-card border border-line bg-ivory px-5 py-4 text-gold">
          <b>Check this:</b> {w}
        </p>
      ))}
      <Card title={`Where each ${hundred} of sales goes`} aside={`${currency} per 100 of sales`}>
        {year.sales.problem ? (
          <p>Unavailable. {year.sales.problem}</p>
        ) : (
          <>
            <p className="-mt-2 mb-4 max-w-3xl text-[17px]">{year.sales.takeaway}</p>
            <Waterfall
              label={`From sales to profit, ${year.label}`}
              bars={year.sales.steps.map((s) => ({
                ...s,
                amount: s.per_100!,
                after: s.after_per_100!,
                text: coins(s.per_100!, currency, s.kind === "change"),
              }))}
              onOpen={(id) => setOpen({ part: "sales", id })}
            />
            <Source part={year.sales} />
            <div className="text-sm text-muted">
              <Explain id="hundred">
                Companies sort their costs differently, so compare similar companies
              </Explain>
            </div>
          </>
        )}
      </Card>
      {data.row_years.length > 1 && (
        <Card title="The same, year by year" aside={`${currency} per 100 of sales`}>
          {data.trend && <p className="-mt-2 mb-3 max-w-3xl">{data.trend}</p>}
          <Grid
            label={`Each ${hundred} of sales, year by year`}
            corner="Year ended"
            columns={[...data.row_years.map((y) => calendarDate(y.end)), "Change"]}
            rows={data.rows.map((r) => ({
              head: <span className={r.kind === "total" ? "font-semibold" : ""}>{r.label}</span>,
              cells: [...r.values, r.change].map((v, i) =>
                v === null ? (
                  <span key={i} className="text-sm text-muted">Unavailable</span>
                ) : (
                  <span key={i} className={r.kind === "total" ? "font-semibold" : ""}>
                    {coins(v, currency, i === r.values.length)}
                  </span>
                ),
              ),
            }))}
          />
          <p className="mt-3 text-sm text-muted">
            A minus means that it takes money away. “Change” is the newest year less the oldest one
            here. A plus on a cost means that the cost became smaller.
          </p>
        </Card>
      )}
      <Card title="How profit becomes cash" aside={currency}>
        {year.cash.problem ? (
          <p>Unavailable. {year.cash.problem}</p>
        ) : (
          <>
            <p className="-mt-2 mb-4 max-w-3xl text-[17px]">{year.cash.takeaway}</p>
            <Waterfall
              label={`From profit to cash, ${year.label}`}
              bars={year.cash.steps.map((s) => ({ ...s, text: signedMoney(s, currency) }))}
              onOpen={(id) => setOpen({ part: "cash", id })}
            />
            <Source part={year.cash} />
            <div className="text-sm text-muted">
              <Explain id="profit_to_cash">Why profit and cash differ</Explain>
            </div>
          </>
        )}
      </Card>
      {open && step && (
        <StepDialog data={data} step={step} part={open.part} year={year} onClose={() => setOpen(null)} />
      )}
    </div>
  );
}
