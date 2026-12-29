import { Check, CircleHelp, TriangleAlert } from "lucide-react";
import type { HealthCheck } from "../api";
import { Card } from "../components/ui";

const TONES = {
  watch: [TriangleAlert, "Watch", "text-gold"],
  unknown: [CircleHelp, "Unknown", "text-muted"],
  good: [Check, "Fine", "text-positive"],
} as const;

export function CheckList({ checks, rules = true }: { checks: HealthCheck[]; rules?: boolean }) {
  return (
    <ul className="divide-y divide-line">
      {checks.map((c) => {
        const [Icon, word, color] = TONES[c.tone];
        return (
          <li key={c.id} className="flex flex-col gap-x-4 py-3 sm:flex-row">
            <span className={`inline-flex w-28 shrink-0 items-center gap-1.5 self-start font-medium ${color}`}>
              <Icon size={18} aria-hidden />
              {word}
            </span>
            <div className="min-w-0">
              <p className="font-medium">{c.title}</p>
              <p>{c.text}</p>
              {rules && <p className="text-sm text-muted">{c.rule}</p>}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

/** What deserves attention stands open. The rest is one click away. */
export function Health({ checks, notCovered }: { checks: HealthCheck[]; notCovered: string[] }) {
  const watch = checks.filter((c) => c.tone === "watch");
  const rest = checks.filter((c) => c.tone !== "watch");
  return (
    <Card title="Portfolio health" aside={`${watch.length} to watch`}>
      {watch.length ? <CheckList checks={watch} /> : <p>None of the checks found something to watch. That does not make it safe.</p>}
      {rest.length > 0 && (
        <details className="mt-2">
          <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Show the other {rest.length} checks</summary>
          <CheckList checks={rest} />
        </details>
      )}
      <details>
        <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">What this does not check yet</summary>
        <ul className="list-disc space-y-1 pl-5 text-muted">
          {notCovered.map((text) => <li key={text}>{text}</li>)}
        </ul>
      </details>
      <p className="mt-2 text-sm text-muted">Fixed rules of thumb, not advice. A concentrated portfolio can be a choice; this only makes sure you see it.</p>
    </Card>
  );
}
