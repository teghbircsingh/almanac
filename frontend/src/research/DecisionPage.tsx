import { type FormEvent, type ReactNode, useState } from "react";
import { Link } from "react-router";
import { type Decision, type DecisionReview, type Lesson, type Luck, type Outcome, type Quality, request, useApi } from "../api";
import { Explain } from "../components/Explain";
import { Badge, Button, Card, Change, Loading, Page, Problem } from "../components/ui";
import { calendarDate, dayOf, price } from "../format";
import { LessonList, WriteLesson } from "./Lessons";
import { Area, Words } from "./Text";
import { GetPrices } from "./Watchlist";
import { KINDS, PARTS } from "./words";

const QUALITY: [Quality, string, string][] = [
  ["reasonable", "Reasonable", "I looked at the right things and weighed them fairly."],
  ["mixed", "Partly reasonable", "Some of it was sound, some was not."],
  ["weak", "Weak", "I rushed, guessed, or ignored something I could have known."],
  ["unsure", "Not sure", ""],
];
const LUCK: [Luck, string][] = [
  ["luck", "Mostly luck, or events nobody could know"],
  ["both", "Some of both"],
  ["reasons", "Mostly the reasons I wrote down"],
  ["unsure", "Too early to tell"],
];
const QUESTIONS: Record<string, string> = {
  why: "Why I judge the decision this way",
  reasoning: "Was my reasoning right?",
  ignored: "Did I ignore anything that spoke against my view?",
  drivers: "What moved the price since?",
  missed: "What did I miss?",
  company: "Did the company do differently from what I expected?",
  case: "Is the case for it better or worse than it was then?",
  again: "Knowing only what I knew then, would I decide the same?",
};
const AFTER: Partial<Record<Decision["kind"], string>> = {
  passed: "If you had bought it that day",
  bought: "From the day you bought",
  sold: "If you had kept it",
};

function Market({ o }: { o: Outcome }) {
  return o.market === null ? <span className="text-sm text-muted">{o.market_missing}</span> : <Change percent={o.market * 100} />;
}

/** Percentage points, because it is one percentage minus another. */
function Points({ value }: { value: number | null }) {
  if (value === null) return <span className="text-muted">Unavailable</span>;
  const size = Math.abs(value * 100).toFixed(1);
  if (Number(size) === 0) return <>The same</>;
  return <>{size} points {value > 0 ? "ahead" : "behind"}</>;
}

function Results({ d, reload }: { d: Decision; reload: () => Promise<unknown> | void }) {
  const { start, rows, so_far: now, missing } = d.after;
  const cell = "px-1 py-3 text-left align-top first:pl-0 sm:px-3";
  return (
    <Card title="What followed" aside={d.prices_to ? `Prices from Alpaca, up to ${calendarDate(d.prices_to)}` : undefined}>
      {missing ? (
        <p>
          {missing} {!d.company_id && <Link to="/companies" className="underline underline-offset-4">Download the company</Link>}
        </p>
      ) : (
        <>
          <p className="text-muted">
            {AFTER[d.kind]}: counted from the close of {price(start!.close)} on {calendarDate(start!.day)}. Splits are taken out and dividends
            count as reinvested. The market is {d.fund.ticker}, a fund of 500 large US companies, over the same days.
          </p>
          <Explain id="against_market">Why the market matters</Explain>
          <div role="region" aria-label="Results over time" tabIndex={0} className="mt-4 overflow-x-auto">
            <table className="figures w-full border-collapse text-[13px] sm:text-sm">
              <thead>
                <tr className="border-b border-line text-muted">
                  {["After", d.ticker, d.fund.ticker, "Against the market"].map((h) => <th key={h} scope="col" className={`${cell} font-medium`}>{h}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map((r) => (
                  <tr key={r.id}>
                    <th scope="row" className={`${cell} font-medium`}>
                      {r.label}
                      {r.planned && <span className="block font-normal text-muted">Your plan</span>}
                    </th>
                    {r.state === "done" ? (
                      <>
                        <td className={cell}><Change percent={r.value * 100} /><span className="block text-muted">to {calendarDate(r.to)}</span></td>
                        <td className={cell}><Market o={r} /></td>
                        <td className={cell}><Points value={r.difference} /></td>
                      </>
                    ) : (
                      <td colSpan={3} className={`${cell} text-muted`}>{r.state === "waiting" ? `Not yet. Due ${calendarDate(r.target)}.` : `Unavailable. ${r.missing}`}</td>
                    )}
                  </tr>
                ))}
                {now && (
                  <tr>
                    <th scope="row" className={`${cell} font-medium`}>So far</th>
                    <td className={cell}><Change percent={now.value * 100} /><span className="block text-muted">to {calendarDate(now.to)}</span></td>
                    <td className={cell}><Market o={now} /></td>
                    <td className={cell}><Points value={now.difference} /></td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          {now?.worth !== undefined && d.amount && (
            <p className="figures mt-4">
              {d.kind === "passed" ? "The imagined " : "The "}{price(Number(d.amount))} would be {price(now.worth)} in {d.ticker}
              {now.market_worth != null && `, or ${price(now.market_worth)} in ${d.fund.ticker}`}, before taxes and costs.
            </p>
          )}
          {d.spin_offs > 0 && (
            <p className="mt-3">The company handed out part of itself as a new share in this time. That value is counted as a loss here, so the real result was better.</p>
          )}
        </>
      )}
      <div className="mt-5"><GetPrices onDone={reload} /></div>
    </Card>
  );
}

function Choices<T extends string>(props: { name: string; title: string; hint: string; options: readonly (readonly [T, string, string?])[]; onPick?: () => void }) {
  return (
    <fieldset>
      <legend className="font-medium">{props.title}</legend>
      <p className="text-sm text-muted">{props.hint}</p>
      <div className="mt-2 space-y-1">
        {props.options.map(([value, label, more]) => (
          <label key={value} className="flex min-h-11 items-start gap-3 py-2">
            <input type="radio" name={props.name} value={value} required onChange={props.onPick} className="mt-1 size-5 shrink-0 accent-accent" />
            <span>{label}{more && <span className="block text-sm text-muted">{more}</span>}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function ReviewForm({ d, shown, onShow, onSaved, results }: { d: Decision; shown: boolean; onShow: () => void; onSaved: (next: Decision) => void; results: ReactNode }) {
  const [judged, setJudged] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setProblem(null);
    try {
      const text = (k: string) => String(form.get(k) ?? "").trim();
      onSaved(
        await request<Decision>(`decisions/${d.id}/reviews`, "POST", {
          quality: form.get("quality"),
          luck: form.get("luck"),
          ...Object.fromEntries(Object.keys(QUESTIONS).map((k) => [k, k === "why" ? text(k) : text(k) || null])),
        }),
      );
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }
  const ask = (name: string) => <Area name={name} label={QUESTIONS[name]} rows={2} />;
  return (
    <form onSubmit={submit} className="space-y-8">
      <Card title="First, the decision">
        <div className="space-y-5">
          <div>
            <p className="text-muted">Read what you wrote above, and try to forget what you know now.</p>
            <Explain id="decision_quality">Decision and result</Explain>
          </div>
          <Choices name="quality" title="How good was the decision, given what you knew then?" hint="A good decision can end badly, and a poor one can end well." options={QUALITY} onPick={() => setJudged(true)} />
          <Area name="why" label={QUESTIONS.why} rows={3} required />
          {ask("ignored")}
          {ask("again")}
          {!shown && (
            <div>
              <Button disabled={!judged} onClick={onShow}>Show what followed</Button>
              {!judged && <p className="mt-1 text-sm text-muted">Choose an answer above first.</p>}
            </div>
          )}
        </div>
      </Card>
      {shown && results}
      {shown && (
        <Card title="Then, the result">
          <div className="space-y-5">
            <Choices name="luck" title="What decided the result so far?" hint="If the whole market moved the same way, it was probably not about this company." options={LUCK} />
            {ask("drivers")}
            {ask("reasoning")}
            {ask("missed")}
            <div>
              {ask("company")}
              {d.company_id && <Link to={`/companies/${d.company_id}`} className="inline-flex min-h-11 items-center text-sm underline underline-offset-4">See its latest figures</Link>}
            </div>
            {ask("case")}
            <p className="text-sm text-muted">A look back cannot be changed or deleted. You can write another one later. Your words are also copied to your Obsidian vault if one is connected.</p>
            {problem && <p role="alert" className="text-negative">{problem}</p>}
            <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save this look back"}</Button>
          </div>
        </Card>
      )}
    </form>
  );
}

function Review({ r, ticker }: { r: DecisionReview; ticker: string | null }) {
  return (
    <li className="py-5">
      <h3 className="text-lg">{dayOf(r.written_at)}</h3>
      <p className="figures text-sm text-muted">
        {r.result ? (
          <span className="flex flex-wrap items-center gap-x-2">
            That day: {ticker} <Change percent={r.result.value * 100} />
            {r.result.market !== null && <>market <Change percent={r.result.market * 100} /></>} up to {calendarDate(r.result.to)}
          </span>
        ) : "No result could be shown that day."}
      </p>
      <dl className="mt-3 grid gap-3 sm:grid-cols-2">
        <div><dt className="text-sm font-medium text-muted">The decision</dt><dd>{r.quality_label}</dd></div>
        <div><dt className="text-sm font-medium text-muted">What decided the result</dt><dd>{r.luck_label}</dd></div>
      </dl>
      <p className="mt-3 rounded-xl bg-ivory px-4 py-3">{r.apart}</p>
      <dl className="mt-3 space-y-3">
        {Object.keys(QUESTIONS).filter((k) => r.body[k]).map((k) => (
          <div key={k}><dt className="text-sm font-medium text-muted">{QUESTIONS[k]}</dt><dd><Words>{r.body[k]}</Words></dd></div>
        ))}
      </dl>
    </li>
  );
}

function Written({ d }: { d: Decision }) {
  return (
    <Card title="What you wrote then" aside={calendarDate(d.day)}>
      <p className="figures text-sm text-muted">
        {d.price !== null && d.price_day ? `Price ${price(d.price)}, close on ${calendarDate(d.price_day)}. ` : "No price was known when you wrote this. "}
        {d.plan && `Planned time: ${d.plan}. `}
        {d.days_late && `Written ${d.days_late} days afterwards, so what you knew by then may have colored it. `}
        {d.thesis_id && <Link to={`/research/theses/${d.thesis_id}`} className="underline underline-offset-4">Open its thesis</Link>}
      </p>
      <dl className="mt-4 space-y-3">
        {Object.keys(PARTS).filter((k) => d.body[k]).map((k) => (
          <div key={k}><dt className="text-sm font-medium text-muted">{PARTS[k]}</dt><dd><Words>{d.body[k]}</Words></dd></div>
        ))}
        {d.later.map((x) => (
          <div key={x.id} className="border-l-2 border-line pl-4"><dt className="text-sm font-medium text-muted">Added {dayOf(x.written_at)}</dt><dd><Words>{x.text}</Words></dd></div>
        ))}
      </dl>
    </Card>
  );
}

function when(d: Decision): string {
  if (d.due) return `${d.plan ? "The time you planned" : "A year"} has passed. This is a good moment to look back.`;
  const last = d.reviews.at(-1);
  if (last && new Date(last.written_at) >= new Date(`${d.due_on}T00:00:00`)) return "You have looked back at this one. You can add another look at any time.";
  return `The best time to look back is ${calendarDate(d.due_on)} or later. Before that, chance decides most of it.`;
}

export function DecisionPage({ id }: { id: string }) {
  const { data: d, error, reload, setData } = useApi<Decision>(`decisions/${id}`);
  const [writing, setWriting] = useState(false);
  const [shown, setShown] = useState(false);
  const [lesson, setLesson] = useState(false);
  if (error && !d) return <Page title="Look back"><Problem message={error} onRetry={reload} /></Page>;
  if (!d) return <Page title="Look back"><Loading label="Finding this decision…" /></Page>;
  const lessonsSaved = (all: Lesson[]) => setData({ ...d, lessons: all.filter((x) => x.entry?.id === d.id) });
  const results = <Results d={d} reload={reload} />;
  const seen = d.reviews.length > 0;
  return (
    <Page title={`${KINDS[d.kind]} ${d.name ?? d.ticker}`} intro={<Link to="/research?tab=watchlist" className="underline underline-offset-4">Paper watchlist</Link>}>
      <div className="space-y-8">
        {d.mistake && <p><Badge tone="warn">You marked this entry as a mistake</Badge></p>}
        <Written d={d} />
        {writing ? (
          <ReviewForm d={d} shown={shown} onShow={() => setShown(true)} results={results} onSaved={(next) => { setData(next); setWriting(false); }} />
        ) : (
          <>
            {!d.mistake && (
              <div className="space-y-2">
                <p>{when(d)}</p>
                <Button tone={d.due ? "primary" : "quiet"} onClick={() => { setWriting(true); setShown(seen); }}>Look back at this decision</Button>
              </div>
            )}
            {seen || shown ? results : (
              <Card title="What followed">
                <p className="text-muted">Folded away on purpose. Once you know the result, the decision looks better or worse than it was.</p>
                <div className="mt-4"><Button tone="quiet" onClick={() => setShown(true)}>Show it anyway</Button></div>
              </Card>
            )}
          </>
        )}
        {seen && (
          <Card title="Your look backs">
            <ul className="divide-y divide-line">{[...d.reviews].reverse().map((r) => <Review key={r.id} r={r} ticker={d.ticker} />)}</ul>
          </Card>
        )}
        <section className="space-y-4">
          <h2 className="text-xl">Lessons from this decision</h2>
          <LessonList lessons={d.lessons} onSaved={lessonsSaved} />
          {lesson ? (
            <WriteLesson entryId={d.id} onCancel={() => setLesson(false)} onSaved={(all) => { lessonsSaved(all); setLesson(false); }} />
          ) : (
            <Button tone="quiet" onClick={() => setLesson(true)}>Write a lesson</Button>
          )}
        </section>
      </div>
    </Page>
  );
}
