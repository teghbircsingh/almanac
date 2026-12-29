import { type FormEvent, useState } from "react";
import { type Assumption, request, type Test, type Thesis, type ThesisChoices, useApi } from "../api";
import { field } from "../components/data";
import { Dialog } from "../components/Dialog";
import { Explain, useEntry } from "../components/Explain";
import { NumberField } from "../components/Field";
import { Grid } from "../components/Tables";
import { Badge, Button, Card, Loading, Problem } from "../components/ui";
import { calendarDate, dayOf } from "../format";
import { Area, Out, Words } from "./Text";
import { ANSWERS, measured, Status, TESTS, testWords } from "./words";

const small = (label: string) => label.replace(/^./, (x) => x.toLowerCase());
type Choice = ThesisChoices["measures"][number];

function Option({ measure }: { measure: Choice }) {
  const title = useEntry(measure.id)?.title ?? measure.id.replaceAll("_", " ");
  return <option value={measure.id}>{title}</option>;
}

/** Percentages and ratios are typed as shown. Money and shares are typed in millions. */
function Level({ measure, currency, value, onChange }: { measure: Choice; currency: string | null; value: number | null; onChange: (value: number | null) => void }) {
  const [unit, scale, min, max] = {
    percent: ["%", 1, -1000, 1000],
    times: ["×", 1, -1000, 10000],
    money: [`${currency ?? ""} million`, 1e6, -1e8, 1e8],
    shares: ["million", 1e6, 0, 1e7],
  }[measure.unit] as [string, number, number, number];
  return <NumberField label="Level" unit={unit} min={min} max={max} value={value === null ? null : value / scale} onChange={(x) => onChange(x === null ? null : x * scale)} />;
}

function AddDialog(props: { thesis: Thesis; onClose: () => void; onSaved: (next: Thesis) => void }) {
  const choices = useApi<ThesisChoices>(`theses/choices/${props.thesis.company_id}`);
  const [id, setId] = useState("");
  const [every, setEvery] = useState<"annual" | "quarterly">("annual");
  const [test, setTest] = useState<Test>("at_least");
  const [level, setLevel] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const measure = choices.data?.measures.find((m) => m.id === id);
  const period = measure?.[every] ? every : measure?.annual ? "annual" : "quarterly";
  const latest = measure?.[period];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setProblem(null);
    try {
      props.onSaved(
        await request<Thesis>(`theses/${props.thesis.id}/assumptions`, "POST", {
          statement: form.get("statement"),
          breaks: form.has("breaks"),
          ...(measure && { measure: id, test, every: period, level: test === "rises" || test === "falls" ? null : level }),
        }),
      );
      props.onClose();
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }

  return (
    <Dialog title="Add an assumption" onClose={props.onClose}>
      {choices.error && !choices.data && <Problem message={choices.error} onRetry={choices.reload} />}
      {!choices.error && !choices.data && <Loading label="Loading the figures…" />}
      {choices.data && (
        <form onSubmit={submit} className="space-y-4">
          <Area name="statement" label="What has to be true?" hint="One small claim, such as “gross margin stays above 40%”." rows={2} max={500} required />
          <label className="block font-medium">
            Figure that tests it
            <select className={field} value={id} onChange={(e) => { setId(e.target.value); setLevel(null); }}>
              <option value="">No figure, I will judge it myself</option>
              {choices.data.measures.map((m) => <Option key={m.id} measure={m} />)}
            </select>
          </label>
          {measure && !latest && <p className="text-gold">Almanac has no usable reports for this company, so nothing could test this yet.</p>}
          {measure && latest && (
            <>
              <p className="text-sm text-muted">
                Latest: {latest.value === null ? `unavailable. ${latest.missing}` : `${measured(latest.value, measure.unit, choices.data.currency)}, ${small(latest.label)}`}
                {latest.filed_on && `. ${latest.form}, filed ${calendarDate(latest.filed_on)}.`}
              </p>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block font-medium">
                  What should happen
                  <select className={field} value={test} onChange={(e) => setTest(e.target.value as Test)}>
                    {(Object.keys(TESTS) as Test[]).map((t) => <option key={t} value={t}>It {TESTS[t]}</option>)}
                  </select>
                </label>
                <label className="block font-medium">
                  Check
                  <select className={field} value={period} onChange={(e) => setEvery(e.target.value as "annual" | "quarterly")}>
                    {measure.annual && <option value="annual">Every full year</option>}
                    {measure.quarterly && <option value="quarterly">Every quarter</option>}
                  </select>
                </label>
              </div>
              {(test === "at_least" || test === "at_most") && <Level key={id} measure={measure} currency={choices.data.currency} value={level} onChange={setLevel} />}
            </>
          )}
          <label className="flex gap-3">
            <input type="checkbox" name="breaks" className="mt-1 size-5 shrink-0 accent-accent" />
            <span>If this proves wrong, the whole thesis is wrong</span>
          </label>
          <p className="text-sm text-muted">Only reports for periods after today's latest count as evidence. This cannot be changed later, but you can drop it with a reason.</p>
          {problem && <p role="alert" className="text-negative">{problem}</p>}
          <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Add assumption"}</Button>
        </form>
      )}
    </Dialog>
  );
}

function ReviewDialog(props: { thesis: Thesis; assumption: Assumption; onClose: () => void; onSaved: (next: Thesis) => void }) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setProblem(null);
    try {
      props.onSaved(
        await request<Thesis>(`theses/${props.thesis.id}/assumptions/${props.assumption.id}/reviews`, "POST", {
          status: form.get("status"),
          note: form.get("note"),
          url: form.get("url") || null,
        }),
      );
      props.onClose();
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }
  return (
    <Dialog title="Your answer" onClose={props.onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Words>{props.assumption.statement}</Words>
        <label className="block font-medium">
          Does it hold?
          <select name="status" className={field}>
            {ANSWERS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            <option value="dropped">Drop it, I no longer rely on this</option>
          </select>
        </label>
        <Area name="note" label="Why?" hint="What did you see, and where?" required />
        <label className="block font-medium">
          Link to the evidence
          <input name="url" className={field} placeholder="https:// (optional)" maxLength={500} />
        </label>
        {props.assumption.measure && <p className="text-sm text-muted">Clear results from the figures stay as they are. Your answer is shown beside them.</p>}
        {problem && <p role="alert" className="text-negative">{problem}</p>}
        <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save answer"}</Button>
      </form>
    </Dialog>
  );
}

function One({ a, currency, onReview }: { a: Assumption; currency: string | null; onReview: () => void }) {
  const title = useEntry(a.measure ?? "")?.title ?? (a.measure ?? "").replaceAll("_", " ");
  const show = (value: number | null) => (value === null || !a.unit ? "Unavailable" : measured(value, a.unit, currency));
  return (
    <li className="py-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <Status status={a.status} label={a.status_label} />
        {a.breaks && <Badge>Essential to the thesis</Badge>}
      </div>
      <p className={`mt-1 text-lg wrap-anywhere ${a.status === "dropped" ? "line-through" : ""}`}>{a.statement}</p>
      {a.measure && <p className="text-muted">{testWords(a, title, currency)}.</p>}
      <p>{a.why}</p>
      <p className="text-sm text-muted">
        Written {dayOf(a.made_at)}
        {!a.start && "."}
        {a.start && (a.start.value === null ? `. The figure was unavailable then.` : `, when it was ${show(a.start.value)} (${small(a.start.label)}).`)}
      </p>
      {a.results.length > 0 && (
        <details open={a.status === "contradicted" || a.status === "review"}>
          <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Evidence from {a.results.length} {a.results.length === 1 ? "report" : "reports"} since</summary>
          <Grid
            label={`Evidence for: ${a.statement}`}
            corner="Period"
            columns={["Value", a.level === null ? "Year earlier" : "Level", "Held?", "Source"]}
            rows={[...a.results].reverse().map((r) => ({
              head: r.label,
              cells: [
                show(r.value),
                show(r.compared),
                r.passed === null ? "Unknown" : r.passed ? "Yes" : "No",
                r.filed_on ? (
                  <span key="s" className="text-sm">
                    {r.url ? <Out href={r.url}>{r.form ?? "Report"}</Out> : r.form}, filed {calendarDate(r.filed_on)}
                    {r.restated && " (since restated)"}
                  </span>
                ) : (
                  <span key="s" className="text-sm text-muted">{r.missing}</span>
                ),
              ],
            }))}
          />
        </details>
      )}
      {a.reviews.map((r) => (
        <div key={r.made_at} className="mt-2 border-l-2 border-line pl-4">
          <p className="text-sm text-muted">
            Your answer on {dayOf(r.made_at)}: {r.status === "dropped" ? "Dropped" : ANSWERS.find(([id]) => id === r.status)?.[1]}
            {r.url && <>. <Out href={r.url}>Evidence</Out></>}
          </p>
          <Words>{r.note}</Words>
        </div>
      ))}
      {a.status !== "dropped" && (
        <div className="mt-3">
          <Button tone={a.status === "review" ? "primary" : "quiet"} aria-label={`Give your answer: ${a.statement}`} onClick={onReview}>Give your answer</Button>
        </div>
      )}
    </li>
  );
}

export function Assumptions({ thesis, onChange }: { thesis: Thesis; onChange: (next: Thesis) => void }) {
  const [open, setOpen] = useState<"add" | Assumption | null>(null);
  return (
    <Card title="Assumptions" aside={<Button tone="quiet" onClick={() => setOpen("add")}>Add an assumption</Button>}>
      <Explain id="assumption">What has to be true, checked against each new report</Explain>
      {thesis.assumptions.length === 0 ? (
        <p>None yet. Pick two or three claims your idea depends on. Almanac can check many of them for you.</p>
      ) : (
        <ul className="divide-y divide-line">
          {thesis.assumptions.map((a) => <One key={a.id} a={a} currency={thesis.currency} onReview={() => setOpen(a)} />)}
        </ul>
      )}
      {open === "add" && <AddDialog thesis={thesis} onClose={() => setOpen(null)} onSaved={onChange} />}
      {open && open !== "add" && <ReviewDialog thesis={thesis} assumption={open} onClose={() => setOpen(null)} onSaved={onChange} />}
    </Card>
  );
}
