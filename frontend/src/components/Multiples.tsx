import { type Multiple, type Multiples as Data, useApi } from "../api";
import { calendarDate, metricValue, price } from "../format";
import { Explain, useEntry } from "./Explain";
import { Grid } from "./Tables";
import { Card, Loading, Problem } from "./ui";

function Name({ id }: { id: string }) {
  return <Explain id={id}>{useEntry(id)?.title ?? id.replaceAll("_", " ")}</Explain>;
}

const times = (value: number) => metricValue(value, "times", null);

function cells(row: Multiple) {
  return [
    row.value === null ? <span className="text-sm text-muted">Unavailable</span> : <b>{times(row.value)}</b>,
    row.usual ? `${times(row.usual.low)} to ${times(row.usual.high)}` : <span className="text-sm text-muted">Too few years</span>,
    row.usual ? times(row.usual.middle) : "–",
    row.prices ? `${price(row.prices.low)} to ${price(row.prices.high)}` : "–",
  ];
}

export function Multiples({ companyId }: { companyId: number }) {
  const { data, error, reload } = useApi<Data>(`companies/${companyId}/multiples`);
  if (!data) {
    return error ? <Problem message={error} onRetry={reload} /> : <Loading label="Comparing with past prices…" />;
  }
  const days = data.rows[0]?.history ?? [];
  const gaps = data.rows.filter((r) => r.missing);
  return (
    <Card title="Price against its own past" aside="Calculated by Almanac">
      {data.missing ? (
        <p>Unavailable. {data.missing}</p>
      ) : (
        <>
          <p className="-mt-2 mb-3 text-muted">
            Today's price of {data.price && price(data.price.close)} (
            {data.price && calendarDate(data.price.day)}) with figures for the{" "}
            {data.period?.replace(/^./, (x) => x.toLowerCase())}
            {data.filed_on && `, filed ${calendarDate(data.filed_on)}`}. Past values use only what was
            public the day after each annual report.
          </p>
          <Grid
            label="Price against its own past"
            corner="Multiple"
            columns={["Now", <Explain key="u" id="usual_range">Usual range</Explain>, "Middle", "Price at usual range"]}
            rows={data.rows.map((r) => ({ head: <Name id={r.id} />, cells: cells(r) }))}
          />
          <p className="mt-3 text-sm text-muted">
            “Price at usual range” assumes the business stands still and only the multiple changes. It
            is a comparison, not a target.
          </p>
          {gaps.map((r) => (
            <p key={r.id} className="mt-1 text-sm text-muted">
              {r.id.replaceAll("_", " ").replace(/^./, (x) => x.toUpperCase())}: {r.missing}
            </p>
          ))}
          {days.length > 0 && (
            <details className="mt-3">
              <summary className="min-h-11 cursor-pointer py-2.5 underline underline-offset-4">
                Show each year
              </summary>
              <Grid
                label="Multiples each year"
                corner="Priced on"
                columns={days.map((d) => calendarDate(d.day))}
                rows={[
                  { head: "Closing price", cells: days.map((d) => price(d.close)) },
                  ...data.rows.map((r) => ({
                    head: <Name id={r.id} />,
                    cells: r.history.map((h) =>
                      h.value === null ? (
                        <span key={h.end} title={h.missing ?? undefined}>
                          <span aria-hidden>–</span>
                          <span className="sr-only">Unavailable. {h.missing}</span>
                        </span>
                      ) : (
                        times(h.value)
                      ),
                    ),
                  })),
                ]}
              />
              <p className="mt-2 text-sm text-muted">Prices are as traded on the day, before later splits.</p>
            </details>
          )}
        </>
      )}
    </Card>
  );
}
