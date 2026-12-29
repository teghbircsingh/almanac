import { useState } from "react";
import type { Performance } from "../api";
import { Explain } from "../components/Explain";
import { dollars, LineChart } from "../components/LineChart";
import { Grid } from "../components/Tables";
import { Toggle } from "../components/Toggle";
import { Card } from "../components/ui";
import { calendarDate, percent } from "../format";
import { gain, money } from "./words";

type Mode = "value" | "growth";
type Dot = { day: string; value: number | null; put_in: number };

export function ValueChart({ data }: { data: Performance }) {
  const [mode, setMode] = useState<Mode>("value");
  const growing = mode === "growth" && !!data.time;
  const days: Dot[] = growing
    ? data.days.filter((d) => d.growth !== undefined).map((d) => ({ day: d.day, value: d.growth! * 100, put_in: 100 }))
    : data.days;
  const last = days.length - 1;
  const names = growing ? ["$100 invested at the start", "The $100 itself"] : ["Value", "Money put in, less money taken out"];
  const say = (i: number) => {
    const point = days[i];
    if (point.value === null) return `${calendarDate(point.day)}: value unavailable, ${money(point.put_in)} put in`;
    return growing
      ? `${calendarDate(point.day)}: $100 became ${money(point.value)}`
      : `${calendarDate(point.day)}: value ${money(point.value)}, ${money(point.put_in)} put in`;
  };
  const monthly = days.filter((d, i) => i === last || d.day.slice(0, 7) !== days[i + 1].day.slice(0, 7));

  return (
    <Card title="Over time" aside={`End of day, to ${calendarDate(data.to!)}`}>
      {data.time && (
        <Toggle
          label="What to show"
          value={mode}
          options={[
            ["value", "Value"],
            ["growth", "Growth of $100"],
          ]}
          onChange={setMode}
        />
      )}
      <LineChart
        key={mode}
        label="Portfolio over time"
        days={days.map((d) => d.day)}
        lines={[
          { name: names[0], values: days.map((d) => d.value), look: "main" },
          { name: names[1], values: days.map((d) => d.put_in), look: "base" },
        ]}
        say={say}
        tick={dollars}
      />
      <div className="mt-2 text-sm text-muted">
        <Explain id={growing ? "time_weighted" : "money_put_in"}>
          {growing ? "Deposits and withdrawals have no effect on this line" : "The gap between the lines is your gain or loss"}
        </Explain>
      </div>
      <details className="mt-2">
        <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Show month ends as a table</summary>
        <Grid
          label="Month ends"
          corner="Last day of data"
          columns={growing ? ["$100 became", "Change"] : ["Value", "Money put in", "Gain or loss"]}
          rows={monthly.toReversed().map((d) => ({
            head: calendarDate(d.day),
            cells: growing
              ? [money(d.value!), percent(d.value! / 100 - 1)]
              : [d.value === null ? "Unavailable" : money(d.value), money(d.put_in), d.value === null ? "Unavailable" : gain(d.value - d.put_in)],
          }))}
        />
      </details>
    </Card>
  );
}
