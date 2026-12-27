import { useState } from "react";
import { type Figure, type Line, type Statements as Data, useApi } from "../api";
import { calendarDate, statementNumber } from "../format";
import { Dialog } from "./Dialog";
import { EntryText, Explain, useEntry } from "./Explain";
import { Toggle } from "./Toggle";
import { Button, Card, Loading, Problem } from "./ui";

const SECTIONS = [
  ["income", "Income statement", "What was sold, what it cost, and what was left."],
  ["balance", "Balance sheet", "What the company owned and owed on the last day of the period."],
  ["cash_flow", "Cash flow", "Where cash came from and where it went."],
] as const;

function unitText(line: Line, currency: string | null): string {
  if (line.unit === "per_share") return `${currency} per share`;
  return line.unit === "shares" ? "million shares" : `${currency} million`;
}

/** Why a cell is empty, in words. */
export function whyMissing(line: Line, kind: Data["kind"], isFinancial: boolean): string {
  if (kind === "quarterly" && line.unit !== "money") {
    return "Companies do not report a separate fourth quarter, and per-share figures and share averages cannot be worked out by subtracting quarters from the year. For other quarters, the SEC's data has no figure.";
  }
  if (line.id.endsWith("_debt")) {
    return "Either the company reported no such debt, or part of it is missing from the SEC's data. A total with a missing part would be too small, so none is shown.";
  }
  if (isFinancial) {
    return "Banks and insurers often do not report this line, because their business works differently.";
  }
  return "The SEC's data has no figure that covers all of this line for this period. The company may not report it, may use its own label, or may only report part of it. It is not zero.";
}

const link = "underline underline-offset-4";

function Filing({ url, form }: { url: string; form: string }) {
  if (!url.startsWith("https://www.sec.gov/")) return <>{form}</>;
  return (
    <a href={url} target="_blank" rel="noreferrer" className={link}>
      {form} on sec.gov
    </a>
  );
}

/** Where a stored figure came from, and what it was before. */
export function FigureSource({ figure, raw }: { figure: Figure; raw: (value: number) => string }) {
  return (
    <>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 border-y border-line py-4">
        <dt className="text-muted">Type</dt>
        <dd>{figure.basis === "reported" ? "Reported by the company" : "Calculated by Almanac"}</dd>
        {figure.method && (
          <>
            <dt className="text-muted">How</dt>
            <dd>{figure.method}</dd>
          </>
        )}
        {figure.original_value !== null && (
          <>
            <dt className="text-muted">As filed</dt>
            <dd className="figures">{raw(figure.original_value)}</dd>
          </>
        )}
        <dt className="text-muted">Source</dt>
        <dd>
          <Filing url={figure.url} form={figure.form} />
        </dd>
        <dt className="text-muted">Filed</dt>
        <dd>{calendarDate(figure.filed_on)}</dd>
        <dt className="text-muted">SEC label</dt>
        <dd className="break-all text-sm">{figure.tag}</dd>
      </dl>
      {figure.notes.length > 0 && (
        <div>
          <h3 className="font-medium">Notes</h3>
          <ul className="list-disc pl-5">
            {figure.notes.map((note) => (
              <li key={note}>{note}.</li>
            ))}
          </ul>
        </div>
      )}
      {figure.earlier.length > 0 && (
        <div>
          <h3 className="font-medium">Earlier versions</h3>
          <ul className="figures">
            {figure.earlier.map((v) => (
              <li key={v.filed_on + v.value}>
                {raw(v.value)}, filed {calendarDate(v.filed_on)} (
                <Filing url={v.url} form={v.form} />)
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

function FigureDetail(props: {
  line: Line;
  label: string;
  figure?: Figure;
  currency: string | null;
  missing: string;
  onClose: () => void;
}) {
  const { line, figure } = props;
  const entry = useEntry(line.id);
  const unit = unitText(line, props.currency);
  const number = (v: number) => statementNumber(v, line.unit);
  // A figure filed without its millions is shown as it was filed.
  const raw = (v: number) => (line.unit === "shares" && v < 1e5 ? v.toLocaleString("en-US") : `${number(v)} ${unit}`);
  return (
    <Dialog title={line.label} onClose={props.onClose}>
      <p className="text-muted">{props.label}</p>
      {!figure ? (
        <>
          <p className="font-medium">Unavailable</p>
          <p>{props.missing}</p>
        </>
      ) : (
        <>
          <p className="figures">
            <span className="font-serif text-3xl">{number(figure.value)}</span>{" "}
            <span className="text-muted">{unit}</span>
          </p>
          <FigureSource figure={figure} raw={raw} />
        </>
      )}
      {entry && (
        <details>
          <summary className={`min-h-11 cursor-pointer py-2.5 ${link}`}>What does this mean?</summary>
          <div className="space-y-4 pt-2">
            <EntryText entry={entry} />
          </div>
        </details>
      )}
    </Dialog>
  );
}

export function Statements(props: { companyId: number; isFinancial: boolean }) {
  const [kind, setKind] = useState<Data["kind"]>("annual");
  const [all, setAll] = useState(false);
  const [open, setOpen] = useState<{ line: Line; period: number } | null>(null);
  const { data, error, reload } = useApi<Data>(
    `companies/${props.companyId}/statements?period=${kind}`,
  );
  const ready = data?.kind === kind ? data : null;
  const few = kind === "annual" ? 5 : 8;
  const periods = ready ? (all ? ready.periods : ready.periods.slice(0, few)) : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Toggle
          label="Period"
          value={kind}
          options={[
            ["annual", "Yearly"],
            ["quarterly", "Quarterly"],
          ]}
          onChange={(k) => {
            setKind(k);
            setOpen(null);
          }}
        />
        {ready && ready.periods.length > few && (
          <Button tone="quiet" onClick={() => setAll(!all)}>
            {all ? "Show fewer" : `Show all ${ready.periods.length}`}
          </Button>
        )}
      </div>
      <p className="text-muted">
        From company filings with the SEC. Select any figure to see its filing, date and history.{" "}
        <abbr title="calculated" className="no-underline">
          <b>c</b>
        </abbr>{" "}
        means calculated by Almanac, <b>*</b> means it has a note or an earlier version, and a dash
        means unavailable, not zero.
      </p>
      {error && !ready && <Problem message={error} onRetry={reload} />}
      {!error && !ready && <Loading label="Working out the statements…" />}
      {ready?.warnings.map((w) => (
        <p key={w} role="note" className="rounded-card border border-line bg-ivory px-5 py-4 text-gold">
          <b>Check this:</b> {w}
        </p>
      ))}
      {ready &&
        periods.length > 0 &&
        SECTIONS.map(([id, title, about]) => (
          <Card key={id} title={title} aside={`${ready.currency}, millions`}>
            <p className="-mt-2 mb-3 text-muted">{about}</p>
            <div className="-mx-6 overflow-x-auto px-6" tabIndex={0} role="region" aria-label={title}>
              <table className="figures w-full text-right">
                <thead>
                  <tr className="border-b border-line text-sm text-muted">
                    <th className="sticky left-0 z-[1] bg-card py-2 pr-4 text-left font-medium">
                      {kind === "annual" ? "Year ended" : "Quarter ended"}
                    </th>
                    {periods.map((p) => (
                      <th key={p.end} scope="col" className="whitespace-nowrap px-2 font-medium">
                        {calendarDate(p.end)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {ready.lines
                    .filter((line) => line.statement === id)
                    .map((line) => (
                      <tr key={line.id}>
                        <th
                          scope="row"
                          className="sticky left-0 z-[1] min-w-32 bg-card sm:min-w-56 pr-4 text-left font-normal"
                        >
                          <Explain id={line.id}>{line.label}</Explain>
                          {line.unit === "shares" && (
                            <span className="sr-only"> in millions of shares</span>
                          )}
                        </th>
                        {periods.map((p, i) => {
                          const figure = p.figures[line.id];
                          const flagged = figure && (figure.notes.length || figure.earlier.length);
                          return (
                            <td key={p.end}>
                              <button
                                type="button"
                                onClick={() => setOpen({ line, period: i })}
                                className="min-h-11 whitespace-nowrap rounded-lg px-2 hover:bg-ivory"
                              >
                                {figure ? (
                                  <>
                                    {statementNumber(figure.value, line.unit)}
                                    <sup className="inline-block w-4 text-left font-semibold text-muted">
                                      {figure.basis === "calculated" && (
                                        <>
                                          <span aria-hidden>c</span>
                                          <span className="sr-only"> calculated</span>
                                        </>
                                      )}
                                      {flagged ? (
                                        <>
                                          <span aria-hidden>*</span>
                                          <span className="sr-only"> has notes</span>
                                        </>
                                      ) : null}
                                    </sup>
                                  </>
                                ) : (
                                  <span className="pr-4 text-muted">
                                    <span aria-hidden>–</span>
                                    <span className="sr-only">Unavailable. Why?</span>
                                  </span>
                                )}
                              </button>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </Card>
        ))}
      {ready && open && periods[open.period] && (
        <FigureDetail
          line={open.line}
          label={periods[open.period].label}
          figure={periods[open.period].figures[open.line.id]}
          currency={ready.currency}
          missing={whyMissing(open.line, kind, props.isFinancial)}
          onClose={() => setOpen(null)}
        />
      )}
    </div>
  );
}
