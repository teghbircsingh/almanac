import { type SummaryData, useApi } from "../api";
import { calendarDate } from "../format";
import { Explain, useEntry } from "./Explain";
import { Badge, Card, Loading, Problem } from "./ui";

type Item = SummaryData["sections"][number]["items"][number];
const KINDS = { fact: "Fact", calculated: "Calculated", estimate: "Estimate" };

function About({ id }: { id: string }) {
  const entry = useEntry(id);
  return entry ? <Explain id={id}>{entry.title}</Explain> : null;
}

function Point({ item }: { item: Item }) {
  return (
    <li className="py-3">
      <p>{item.text}</p>
      <div className="flex flex-wrap items-center gap-x-4 text-sm text-muted">
        <Badge>{KINDS[item.kind]}</Badge>
        {item.sources.map((s) => (
          <span key={s.label + s.filed_on}>
            {s.url ? (
              <a href={s.url} target="_blank" rel="noreferrer" className="underline underline-offset-4">
                {s.label}
              </a>
            ) : (
              s.label
            )}
            , {calendarDate(s.filed_on)}
          </span>
        ))}
        {item.about && <About id={item.about} />}
      </div>
    </li>
  );
}

function Plain({ items }: { items: string[] }) {
  return (
    <ul className="list-disc space-y-1 pl-5">
      {items.map((x) => (
        <li key={x}>{x}</li>
      ))}
    </ul>
  );
}

export function Summary({ companyId }: { companyId: number }) {
  const { data, error, reload } = useApi<SummaryData>(`companies/${companyId}/summary`);
  if (!data) {
    return error ? <Problem message={error} onRetry={reload} /> : <Loading label="Writing the summary…" />;
  }
  return (
    <div className="space-y-6">
      <Card title={data.status} aside={data.type_label}>
        <p>{data.status_reason}</p>
        <p className="mt-2 text-muted">
          Written by fixed rules from stored figures, not by AI.
          {data.figures_to && ` Latest balance sheet: ${calendarDate(data.figures_to)}.`}
          {data.price_on && ` Price: ${calendarDate(data.price_on)}.`}
        </p>
      </Card>
      {data.sections.map((s) => (
        <Card key={s.id} title={s.title}>
          {s.items.length > 0 ? (
            <ul className="divide-y divide-line">
              {s.items.map((item) => (
                <Point key={item.text} item={item} />
              ))}
            </ul>
          ) : (
            <p className="text-muted">
              {s.id === "for" || s.id === "against"
                ? "None of our simple checks raised a point here. That does not mean there are none."
                : "Unavailable. The stored figures are not enough to say anything here."}
            </p>
          )}
        </Card>
      ))}
      <Card title="What is missing">
        <div className="space-y-4">
          {data.gaps.length > 0 && <Plain items={data.gaps} />}
          <div>
            <h3 className="font-medium">Not covered at all</h3>
            <Plain items={data.not_covered} />
          </div>
        </div>
      </Card>
      <Card title="Questions only you can answer">
        <Plain items={data.questions} />
      </Card>
    </div>
  );
}
