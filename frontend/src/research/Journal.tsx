import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { type Company, type JournalEntry, type JournalKind, request, type ThesisRow, useApi } from "../api";
import { field } from "../components/data";
import { Dialog } from "../components/Dialog";
import { Badge, Button, Card, Loading, Problem } from "../components/ui";
import { calendarDate, dayOf, price } from "../format";
import { Area, Words } from "./Text";
import { FromLessons } from "./Lessons";
import { KINDS, PARTS } from "./words";

const PLANS = [[1, "1 month"], [3, "3 months"], [6, "6 months"], [12, "1 year"], [24, "2 years"], [36, "3 years"], [60, "5 years"], [120, "10 years"]] as const;
const WHY: Record<JournalKind, string> = {
  bought: "Why did you buy?",
  sold: "Why did you sell?",
  passed: "Why did you pass?",
  note: "What do you want to remember?",
};

function Write({ onSaved, onCancel }: { onSaved: (entries: JournalEntry[]) => void; onCancel: () => void }) {
  const [search] = useSearchParams();
  const companies = useApi<Company[]>("companies");
  const theses = useApi<ThesisRow[]>("theses");
  const [kind, setKind] = useState<JournalKind>(() => {
    const asked = search.get("kind");
    return asked && asked in KINDS ? (asked as JournalKind) : "bought";
  });
  const [ticker, setTicker] = useState(search.get("ticker") ?? "");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const now = new Date();
  const today = new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
  const mine = theses.data?.filter((t) => t.ticker && t.ticker === ticker.trim().toUpperCase()) ?? [];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim() || null;
    setBusy(true);
    setProblem(null);
    try {
      onSaved(
        await request<JournalEntry[]>("journal", "POST", {
          kind,
          day: form.get("day"),
          ticker: ticker.trim() || null,
          thesis_id: Number(form.get("thesis_id")) || null,
          hold_months: Number(form.get("hold_months")) || null,
          amount: text("amount")?.replace(/[$,\s]/g, "") ?? null,
          ...Object.fromEntries(Object.keys(PARTS).map((k) => [k, k === "why" ? String(form.get(k) ?? "") : text(k)])),
        }),
      );
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }

  return (
    <Card title="Write an entry">
      <form onSubmit={submit} className="space-y-5">
        <p className="text-muted">
          Write it now, before you know how it turns out. Entries cannot be changed or deleted, but you can add to them. Your words
          are also copied to your Obsidian vault if one is connected.
        </p>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block font-medium">
            What you did
            <select className={field} value={kind} onChange={(e) => setKind(e.target.value as JournalKind)}>
              {(Object.keys(KINDS) as JournalKind[]).map((k) => <option key={k} value={k}>{KINDS[k]}</option>)}
            </select>
          </label>
          <label className="block font-medium">
            Date
            <input name="day" type="date" className={field} required max={today} defaultValue={today} />
          </label>
          <label className="block font-medium">
            Ticker
            <input className={field} list="journal-tickers" required={kind !== "note"} maxLength={12} autoCapitalize="characters" autoComplete="off" spellCheck={false} value={ticker} onChange={(e) => setTicker(e.target.value)} />
            <datalist id="journal-tickers">
              {companies.data?.map((c) => c.ticker && <option key={c.id} value={c.ticker}>{c.name}</option>)}
            </datalist>
          </label>
          {kind !== "note" && (
            <label className="block font-medium">
              {kind === "passed" ? "Imagined amount in dollars" : "Amount in dollars"}
              <input name="amount" className={`${field} figures`} inputMode="decimal" autoComplete="off" placeholder="Optional" />
              <span className="text-sm font-normal text-muted">Stays on this Mac. Left out of Obsidian unless you change that in Settings.</span>
            </label>
          )}
          {kind !== "note" && (
            <label className="block font-medium">
              {kind === "bought" ? "How long I plan to hold" : "How long before I look back"}
              <select name="hold_months" className={field} defaultValue="">
                <option value="">No plan (look back after a year)</option>
                {PLANS.map(([months, label]) => <option key={months} value={months}>{label}</option>)}
              </select>
            </label>
          )}
          {mine.length > 0 && (
            <label className="block font-medium">
              Thesis behind it
              <select name="thesis_id" className={field} defaultValue={search.get("thesis") ?? ""}>
                <option value="">None</option>
                {mine.map((t) => <option key={t.id} value={t.id}>{dayOf(t.created_at)}: {t.summary.slice(0, 50)}</option>)}
              </select>
            </label>
          )}
        </div>
        <FromLessons />
        {kind === "passed" && <Area name="drew" label={PARTS.drew} hint="The case for it, as you saw it. You will want both sides later." rows={2} />}
        <Area name="why" label={WHY[kind]} rows={4} required />
        <Area name="expected" label={PARTS.expected} rows={2} />
        <Area name="unsure" label={PARTS.unsure} hint="Include your biggest worry." rows={2} />
        <Area name="change_mind" label={PARTS.change_mind} rows={2} />
        <details>
          <summary className="min-h-11 cursor-pointer py-2.5 underline underline-offset-4">More questions</summary>
          <div className="space-y-5">
            <Area name="evidence" label={PARTS.evidence} hint="An article, a friend, a figure, a rising price?" rows={2} />
            <Area name="feeling" label={PARTS.feeling} hint="Excited, worried, afraid of missing out? It helps later." rows={2} />
            <Area name="catalysts" label={PARTS.catalysts} hint="A launch, a court ruling, the next report." rows={2} />
          </div>
        </details>
        {problem && <p role="alert" className="text-negative">{problem}</p>}
        <div className="flex flex-wrap gap-3">
          <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save entry"}</Button>
          <Button tone="quiet" disabled={busy} onClick={onCancel}>Cancel</Button>
        </div>
      </form>
    </Card>
  );
}

function Later({ entry, onClose, onSaved }: { entry: JournalEntry; onClose: () => void; onSaved: (entries: JournalEntry[]) => void }) {
  const [problem, setProblem] = useState<string | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    try {
      onSaved(await request<JournalEntry[]>(`journal/${entry.id}/additions`, "POST", { text: form.get("text"), mistake: form.has("mistake") }));
      onClose();
    } catch (error) {
      setProblem((error as Error).message);
    }
  }
  return (
    <Dialog title="Add to this entry" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Area name="text" label="What do you want to add?" hint="The entry itself stays as you wrote it." required />
        <label className="flex gap-3">
          <input type="checkbox" name="mistake" className="mt-1 size-5 shrink-0 accent-accent" />
          <span>This entry was entered by mistake</span>
        </label>
        {problem && <p role="alert" className="text-negative">{problem}</p>}
        <Button type="submit">Add</Button>
      </form>
    </Dialog>
  );
}

function Entry({ e, onAdd }: { e: JournalEntry; onAdd: () => void }) {
  return (
    <li className="rounded-card border border-line bg-card p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 className="text-xl">
          {KINDS[e.kind]} {e.company_id ? <Link to={`/companies/${e.company_id}`} className="underline underline-offset-4">{e.name}</Link> : e.ticker}
        </h2>
        <p className="text-sm text-muted">{calendarDate(e.day)}</p>
      </div>
      <p className="figures text-sm text-muted">
        {e.ticker && (e.price !== null && e.price_day ? `Price ${price(e.price)}, close on ${calendarDate(e.price_day)}. ` : "Price that day unavailable. ")}
        {e.amount && `${e.kind === "passed" ? "Imagined amount" : "Amount"} ${price(Number(e.amount))}. `}
        {e.days_late && `Written ${dayOf(e.written_at)}, ${e.days_late} ${e.days_late === 1 ? "day" : "days"} afterwards. `}
        {e.thesis_id && <Link to={`/research/theses/${e.thesis_id}`} className="underline underline-offset-4">Open its thesis</Link>}
      </p>
      {e.mistake && <p className="mt-2"><Badge tone="warn">You marked this as a mistake</Badge></p>}
      <dl className="mt-4 space-y-3">
        {Object.keys(PARTS).filter((k) => e.body[k]).map((k) => (
          <div key={k}>
            <dt className="text-sm font-medium text-muted">{PARTS[k]}</dt>
            <dd><Words>{e.body[k]}</Words></dd>
          </div>
        ))}
        {e.later.map((x) => (
          <div key={x.id} className="border-l-2 border-line pl-4">
            <dt className="text-sm font-medium text-muted">Added {dayOf(x.written_at)}</dt>
            <dd><Words>{x.text}</Words></dd>
          </div>
        ))}
      </dl>
      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2">
        {e.kind !== "note" && !e.mistake && <Link to={`/research/decisions/${e.id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">Look back at this decision</Link>}
        <Button tone="quiet" aria-label={`Add to the entry of ${calendarDate(e.day)}`} onClick={onAdd}>Add a later thought</Button>
      </div>
    </li>
  );
}

export function Journal() {
  const [search] = useSearchParams();
  const { data, error, reload, setData } = useApi<JournalEntry[]>("journal");
  const [writing, setWriting] = useState(search.has("ticker") || search.has("kind"));
  const [adding, setAdding] = useState<JournalEntry | null>(null);
  const [only, setOnly] = useState("");
  if (error && !data) return <Problem message={error} onRetry={reload} />;
  if (!data) return <Loading label="Opening your journal…" />;
  const tickers = [...new Set(data.flatMap((e) => e.ticker ?? []))].sort();
  return (
    <div className="space-y-6">
      {writing ? (
        <Write
          onCancel={() => setWriting(false)}
          onSaved={(next) => {
            setData(next);
            setWriting(false);
          }}
        />
      ) : (
        <Button onClick={() => setWriting(true)}>Write an entry</Button>
      )}
      {data.length === 0 && !writing && (
        <Card title="Your journal is empty">
          <p className="text-muted">Write down why you bought, sold or passed. In a year you can see whether you were right for the right reasons.</p>
        </Card>
      )}
      {tickers.length > 1 && (
        <label className="block max-w-xs font-medium">
          Show
          <select className={field} value={only} onChange={(e) => setOnly(e.target.value)}>
            <option value="">Everything</option>
            {tickers.map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
      )}
      <ul className="space-y-4">
        {data.filter((e) => !only || e.ticker === only).map((e) => <Entry key={e.id} e={e} onAdd={() => setAdding(e)} />)}
      </ul>
      {adding && <Later entry={adding} onClose={() => setAdding(null)} onSaved={setData} />}
    </div>
  );
}
