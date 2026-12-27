import { TriangleAlert } from "lucide-react";
import { useApi, type Warning } from "../api";
import { calendarDate } from "../format";
import { Explain } from "./Explain";
import { Card, Problem } from "./ui";

/** Appears only when the company's own figures trigger something. */
export function Warnings({ companyId }: { companyId: number }) {
  const { data, error, reload } = useApi<Warning[]>(`companies/${companyId}/warnings`);
  if (error && !data) return <Problem message={error} onRetry={reload} />;
  if (!data?.length) return null;
  return (
    <Card title="Numbers that deserve a second look" aside="Calculated by Almanac">
      <ul className="divide-y divide-line">
        {data.map((w) => (
          <li key={w.id} className="py-3 first:pt-0">
            <h3 className="flex items-center gap-2 font-medium">
              <TriangleAlert size={16} className="shrink-0 text-gold" aria-hidden />
              <Explain id={w.id}>{w.title}</Explain>
            </h3>
            <p>{w.because}</p>
            <p className="text-muted">
              <b className="font-medium text-ink">Check next:</b> {w.check}
            </p>
            <p className="text-sm text-muted">
              Source:{" "}
              {w.sources.map((s, i) => (
                <span key={`${s.label}${s.url}`}>
                  {i > 0 && "; "}
                  {s.url ? (
                    <a href={s.url} target="_blank" rel="noreferrer" className="underline underline-offset-4">{s.label}</a>
                  ) : (
                    s.label
                  )}
                  , filed {calendarDate(s.filed_on)}
                </span>
              ))}
              .
            </p>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-sm text-muted">These are prompts to look closer. They are not verdicts.</p>
    </Card>
  );
}
