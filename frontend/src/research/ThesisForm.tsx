import { type FormEvent, useState } from "react";
import { type Horizon, type Point, request, type Stage, type Thesis, type ThesisChoices, type ThesisVersion, useApi } from "../api";
import { field } from "../components/data";
import { Explain } from "../components/Explain";
import { Button, Card, Loading, Problem } from "../components/ui";
import { calendarDate, dayOf } from "../format";
import { Area } from "./Text";
import { HORIZONS, STAGES } from "./words";

type Side = "for" | "against";
const blank = (): Point => ({ text: "", from: "you", url: null, sources: [] });
const lines = (text: FormDataEntryValue | null) => String(text ?? "").split("\n").map((x) => x.trim()).filter(Boolean);

function Points(props: { side: Side; title: string; hint: string; points: Point[]; offered: ThesisChoices["points"][Side]; onChange: (next: Point[]) => void }) {
  const { points, onChange } = props;
  const left = props.offered.filter((o) => !points.some((p) => p.text === o.text));
  const set = (i: number, part: Partial<Point>) => onChange(points.map((p, j) => (i === j ? { ...p, ...part } : p)));
  return (
    <fieldset>
      <legend className="font-medium">{props.title}</legend>
      <p className="text-sm text-muted">{props.hint}</p>
      <ul className="space-y-3">
        {points.map((p, i) => (
          <li key={i} className="flex flex-wrap items-center gap-3">
            {p.from === "almanac" ? (
              <p className="min-w-0 flex-1 basis-64">
                {p.text}{" "}
                <span className="text-sm text-muted">From Almanac{p.sources[0] && `, ${p.sources[0].label}, ${calendarDate(p.sources[0].filed_on)}`}.</span>
              </p>
            ) : (
              <>
                <input aria-label={`${props.title}, point ${i + 1}`} className={`${field} min-w-0 flex-1 basis-64`} maxLength={500} value={p.text} onChange={(e) => set(i, { text: e.target.value })} />
                <input aria-label={`${props.title}, link ${i + 1}`} placeholder="https:// (optional source)" className={`${field} min-w-0 flex-1 basis-40`} maxLength={500} value={p.url ?? ""} onChange={(e) => set(i, { url: e.target.value })} />
              </>
            )}
            <Button tone="quiet" aria-label={`Remove point ${i + 1}, ${props.title.toLowerCase()}`} onClick={() => onChange(points.filter((_, j) => j !== i))}>Remove</Button>
          </li>
        ))}
      </ul>
      <div className="mt-3">
        <Button tone="quiet" onClick={() => onChange([...points, blank()])}>Add your own point</Button>
      </div>
      {left.length > 0 && (
        <details className="mt-2">
          <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Points Almanac found in the figures ({left.length})</summary>
          <ul className="divide-y divide-line">
            {left.map((o) => (
              <li key={o.text} className="flex items-center justify-between gap-4 py-2">
                <span>{o.text}</span>
                <Button tone="quiet" aria-label={`Use: ${o.text}`} onClick={() => onChange([...points.filter((p) => p.text), { ...o, from: "almanac", url: null }])}>Use</Button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </fieldset>
  );
}

/** Writes a new thesis, or a new version of one. The old version is never touched. */
export function ThesisForm(props: { companyId: number; thesis?: Thesis; onSaved: (saved: Thesis) => void; onCancel?: () => void }) {
  const old: ThesisVersion | undefined = props.thesis?.versions.at(-1);
  const choices = useApi<ThesisChoices>(`theses/choices/${props.companyId}`);
  const [points, setPoints] = useState<Record<Side, Point[]>>({ for: old?.for ?? [blank()], against: old?.against ?? [blank()] });
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const side = (key: Side) => points[key].filter((p) => p.text.trim()).map((p) => ({ text: p.text, url: p.url || null, origin: p.from }));
    const picked = String(form.get("valuation") ?? "");
    const body = {
      summary: form.get("summary"),
      stage: form.get("stage"),
      horizon: form.get("horizon") || null,
      evidence_for: side("for"),
      evidence_against: side("against"),
      wrong_if: lines(form.get("wrong_if")),
      expected: lines(form.get("expected")),
      catalysts: lines(form.get("catalysts")),
      questions: lines(form.get("questions")),
      valuation: picked === "" ? null : picked === "keep" ? "keep" : Number(picked),
    };
    setBusy(true);
    setProblem(null);
    try {
      props.onSaved(
        props.thesis
          ? await request<Thesis>(`theses/${props.thesis.id}/versions`, "POST", { ...body, change_note: form.get("change_note") })
          : await request<Thesis>("theses", "POST", { ...body, company_id: props.companyId }),
      );
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }

  if (choices.error && !choices.data) return <Problem message={choices.error} onRetry={choices.reload} />;
  if (!choices.data) return <Loading label="Collecting what the figures say…" />;
  const c = choices.data;
  return (
    <Card title={old ? "Write an update" : "Write your thesis"}>
      <form onSubmit={submit} className="space-y-6">
        <p className="text-muted">
          Once saved, this version cannot be changed or deleted. An update is added beside it. Your words are also copied to your
          Obsidian vault if one is connected.
        </p>
        {old && <Area name="change_note" label="What changed, and why?" hint="What did you believe before, and what new evidence came in?" required />}
        <Area name="summary" label="The idea" hint="Why might this be worth more, or less, than people think? A few plain sentences." rows={5} required value={old?.summary} />
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block font-medium">
            Where you are with it
            <select name="stage" className={field} defaultValue={old?.stage ?? "researching"}>
              {(Object.keys(STAGES) as Stage[]).map((s) => <option key={s} value={s}>{STAGES[s]}</option>)}
            </select>
          </label>
          <label className="block font-medium">
            Time horizon
            <select name="horizon" className={field} defaultValue={old?.horizon ?? ""}>
              <option value="">Not decided</option>
              {(Object.keys(HORIZONS) as Horizon[]).map((h) => <option key={h} value={h}>{HORIZONS[h]}</option>)}
            </select>
          </label>
        </div>
        <Points side="for" title="Evidence for" hint="Facts, not hopes. Add a link where you have one." points={points.for} offered={c.points.for} onChange={(next) => setPoints({ ...points, for: next })} />
        <Points side="against" title="Evidence against" hint="The best case a skeptic would make. If this is empty, look harder." points={points.against} offered={c.points.against} onChange={(next) => setPoints({ ...points, against: next })} />
        <div>
          <Explain id="wrong_if"><span className="font-medium">What would prove you wrong</span></Explain>
          <Area name="wrong_if" label="One per line" hint="Something you could really see, such as “sales fall two years in a row”." required value={old?.wrong_if.join("\n")} />
        </div>
        <Area name="expected" label="What you expect the figures to show" hint="One per line. You can tie these to real figures in the next step." value={old?.expected.join("\n")} />
        <Area name="catalysts" label="Events that could matter" hint="One per line." rows={2} value={old?.catalysts.join("\n")} />
        <Area name="questions" label="Open questions" hint="One per line." rows={2} value={old?.questions.join("\n")} />
        <label className="block font-medium">
          Valuation to keep with it
          <span className="block text-sm font-normal text-muted">Save your assumptions on the company's Valuation tab to see them here. The thesis keeps its own copy.</span>
          <select name="valuation" className={field} defaultValue={old?.valuation ? "keep" : ""}>
            <option value="">None</option>
            {old?.valuation && <option value="keep">Keep the one from {dayOf(old.valuation.saved_at)}</option>}
            {c.valuations.map((v) => <option key={v.id} value={v.id}>{v.name ?? "Saved assumptions"}, {dayOf(v.saved_at)}</option>)}
          </select>
        </label>
        {problem && <p role="alert" className="text-negative">{problem}</p>}
        <div className="flex flex-wrap gap-3">
          <Button type="submit" disabled={busy}>{busy ? "Saving…" : old ? "Save this update" : "Save thesis"}</Button>
          {props.onCancel && <Button tone="quiet" disabled={busy} onClick={props.onCancel}>Cancel</Button>}
        </div>
      </form>
    </Card>
  );
}
