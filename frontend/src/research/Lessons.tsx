import { Lightbulb } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { type Lesson, type LessonTopic, request, useApi } from "../api";
import { field } from "../components/data";
import { Dialog } from "../components/Dialog";
import { Badge, Button, Card, EmptyState, Loading, Problem } from "../components/ui";
import { calendarDate, dayOf } from "../format";
import { Area, Words } from "./Text";
import { KINDS } from "./words";

const TOPICS: Record<LessonTopic, string> = {
  reasoning: "How I reason",
  information: "Information I missed",
  valuation: "Price and value",
  patience: "Patience and timing",
  feelings: "Feelings",
  luck: "Luck and risk",
  other: "Other",
};

export function WriteLesson(props: { entryId?: number; onSaved: (lessons: Lesson[]) => void; onCancel: () => void }) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setProblem(null);
    try {
      props.onSaved(
        await request<Lesson[]>("lessons", "POST", {
          topic: form.get("topic"),
          text: form.get("text"),
          next_time: String(form.get("next_time") ?? "").trim() || null,
          entry_id: props.entryId ?? null,
        }),
      );
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }
  return (
    <Card title="Write a lesson">
      <form onSubmit={submit} className="space-y-5">
        <p className="text-muted">
          Lessons cannot be changed or deleted. If one stops being true, you can say so. Your words are also copied to your Obsidian
          vault if one is connected.
        </p>
        <Area name="text" label="What did you learn?" hint="About how you decide. One result can be luck, so ask if it would also hold for the next company." required />
        <Area name="next_time" label="What will you do differently next time?" hint="Something small enough to really do." rows={2} />
        <label className="block max-w-xs font-medium">
          Subject
          <select name="topic" className={field}>
            {Object.entries(TOPICS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>
        {problem && <p role="alert" className="text-negative">{problem}</p>}
        <div className="flex flex-wrap gap-3">
          <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save lesson"}</Button>
          <Button tone="quiet" disabled={busy} onClick={props.onCancel}>Cancel</Button>
        </div>
      </form>
    </Card>
  );
}

/** Your own lessons, within reach while you write about the next decision. */
export function FromLessons() {
  const { data } = useApi<Lesson[]>("lessons");
  const mine = data?.filter((x) => !x.retired) ?? [];
  if (!mine.length) return null;
  return (
    <details className="rounded-xl bg-ivory px-4">
      <summary className="min-h-11 cursor-pointer py-2.5 underline underline-offset-4">Read your lessons first ({mine.length})</summary>
      <ul className="list-disc space-y-1 pb-4 pl-5">
        {mine.map((x) => <li key={x.id} className="whitespace-pre-wrap wrap-anywhere">{x.next_time ?? x.text}</li>)}
      </ul>
    </details>
  );
}

function AddNote({ lesson, onClose, onSaved }: { lesson: Lesson; onClose: () => void; onSaved: (lessons: Lesson[]) => void }) {
  const [problem, setProblem] = useState<string | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    try {
      onSaved(await request<Lesson[]>(`lessons/${lesson.id}/notes`, "POST", { text: form.get("text"), retired: form.has("retired") }));
      onClose();
    } catch (error) {
      setProblem((error as Error).message);
    }
  }
  return (
    <Dialog title="Add to this lesson" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Area name="text" label="What do you want to add?" hint="The lesson itself stays as you wrote it." max={500} required />
        <label className="flex gap-3">
          <input type="checkbox" name="retired" defaultChecked={lesson.retired} className="mt-1 size-5 shrink-0 accent-accent" />
          <span>I no longer hold this lesson to be true</span>
        </label>
        {problem && <p role="alert" className="text-negative">{problem}</p>}
        <Button type="submit">Add</Button>
      </form>
    </Dialog>
  );
}

export function LessonList({ lessons, onSaved }: { lessons: Lesson[]; onSaved: (lessons: Lesson[]) => void }) {
  const [adding, setAdding] = useState<Lesson | null>(null);
  return (
    <>
      <ul className="space-y-4">
        {lessons.map((x) => (
          <li key={x.id} className="rounded-card border border-line bg-card p-6">
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
              <Badge>{x.topic_label}</Badge>
              {x.retired && <Badge tone="warn">No longer true for you</Badge>}
              Written {dayOf(x.written_at)}
            </p>
            <div className="mt-3 text-lg"><Words>{x.text}</Words></div>
            {x.next_time && (
              <div className="mt-3">
                <p className="text-sm font-medium text-muted">Next time</p>
                <Words>{x.next_time}</Words>
              </div>
            )}
            {x.notes.map((n) => (
              <div key={n.id} className="mt-3 border-l-2 border-line pl-4">
                <p className="text-sm font-medium text-muted">Added {dayOf(n.written_at)}</p>
                <Words>{n.text}</Words>
              </div>
            ))}
            <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2">
              {x.entry && (
                <Link to={x.entry.kind === "note" ? "/research?tab=journal" : `/research/decisions/${x.entry.id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
                  From: {KINDS[x.entry.kind]} {x.entry.ticker}, {calendarDate(x.entry.day)}
                </Link>
              )}
              <Button tone="quiet" aria-label={`Add to the lesson of ${dayOf(x.written_at)}`} onClick={() => setAdding(x)}>Add a later thought</Button>
            </div>
          </li>
        ))}
      </ul>
      {adding && <AddNote lesson={adding} onClose={() => setAdding(null)} onSaved={onSaved} />}
    </>
  );
}

export function Lessons() {
  const { data, error, reload, setData } = useApi<Lesson[]>("lessons");
  const [writing, setWriting] = useState(false);
  const [only, setOnly] = useState("");
  if (error && !data) return <Problem message={error} onRetry={reload} />;
  if (!data) return <Loading label="Opening your lessons…" />;
  const used = [...new Set(data.map((x) => x.topic))];
  return (
    <div className="space-y-6">
      {writing ? (
        <WriteLesson onCancel={() => setWriting(false)} onSaved={(next) => { setData(next); setWriting(false); }} />
      ) : (
        <Button onClick={() => setWriting(true)}>Write a lesson</Button>
      )}
      {data.length === 0 && !writing && (
        <EmptyState icon={Lightbulb} title="No lessons yet">
          <p>The best ones come from looking back at a decision. Write how you want to decide next time, not only how one share turned out.</p>
        </EmptyState>
      )}
      {used.length > 1 && (
        <label className="block max-w-xs font-medium">
          Show
          <select className={field} value={only} onChange={(e) => setOnly(e.target.value)}>
            <option value="">Everything</option>
            {used.map((t) => <option key={t} value={t}>{TOPICS[t]}</option>)}
          </select>
        </label>
      )}
      <LessonList lessons={data.filter((x) => !only || x.topic === only)} onSaved={setData} />
    </div>
  );
}
