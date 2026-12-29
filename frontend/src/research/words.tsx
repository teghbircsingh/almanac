import { Check, CircleDashed, CircleHelp, Clock, Minus, TriangleAlert, X } from "lucide-react";
import type { Assumption, AssumptionStatus, Horizon, JournalKind, MeasureUnit, Stage, Test, Verdict } from "../api";
import { metricValue } from "../format";

export const STAGES: Record<Stage, string> = { researching: "Researching", owned: "I own it", passed: "I passed", closed: "Closed" };
export const HORIZONS: Record<Horizon, string> = { under_1: "Under a year", "1_to_3": "1 to 3 years", "3_to_5": "3 to 5 years", over_5: "Over 5 years" };
export const KINDS: Record<JournalKind, string> = { bought: "Bought", sold: "Sold", passed: "Passed", note: "Note" };
export const TESTS: Record<Test, string> = {
  at_least: "stays at or above",
  at_most: "stays at or below",
  rises: "is higher than a year earlier",
  falls: "is lower than a year earlier",
};
export const PARTS: Record<string, string> = {
  why: "Why",
  drew: "What drew me to it",
  expected: "What I expect to happen",
  unsure: "What I am unsure about",
  catalysts: "Events that could matter",
  evidence: "What influenced me",
  feeling: "How I feel about it",
  change_mind: "What would change my mind",
  horizon: "How long I plan to hold or wait",
};
/** What you can answer yourself. "Needs your review" is a question, not an answer. */
export const ANSWERS: [AssumptionStatus, string][] = [
  ["supported", "Supported"],
  ["partly", "Partly supported"],
  ["contradicted", "Contradicted"],
  ["too_early", "Too early to say"],
  ["unknown", "Not enough information"],
];

const LOOKS = {
  supported: [Check, "text-positive"],
  partly: [CircleDashed, "text-gold"],
  contradicted: [X, "text-negative"],
  too_early: [Clock, "text-muted"],
  unknown: [CircleHelp, "text-muted"],
  review: [TriangleAlert, "text-gold"],
  dropped: [Minus, "text-muted"],
} as const;
const VERDICTS = { none: "unknown", broken: "contradicted", look: "review", holding: "supported", early: "too_early" } as const;

/** Always an icon and a word, never color alone. */
export function Status({ status, label }: { status: AssumptionStatus; label: string }) {
  const [Icon, color] = LOOKS[status];
  return (
    <span className={`inline-flex items-center gap-1.5 font-medium ${color}`}>
      <Icon size={18} className="shrink-0" aria-hidden />
      {label}
    </span>
  );
}
export const VerdictLabel = ({ verdict }: { verdict: Verdict }) => <Status status={VERDICTS[verdict.id]} label={verdict.label} />;

export function measured(value: number, unit: MeasureUnit, currency: string | null): string {
  if (unit !== "shares") return metricValue(value, unit, currency);
  return `${(value / 1e6).toLocaleString("en-US", { maximumFractionDigits: 0 })} million`;
}

export function testWords(a: Pick<Assumption, "test" | "level" | "unit" | "every">, title: string, currency: string | null): string {
  if (!a.test || !a.unit) return "";
  const level = a.level === null ? "" : ` ${measured(a.level, a.unit, currency)}`;
  return `${title} ${TESTS[a.test]}${level}, checked every ${a.every === "annual" ? "year" : "quarter"}`;
}
