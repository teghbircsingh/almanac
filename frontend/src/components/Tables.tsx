import type { ReactNode } from "react";
import type { Sensitivity, Unit } from "../api";
import { percent, worth } from "../format";

/** A table that scrolls sideways on a phone and can be reached by keyboard. */
export function Grid(props: {
  label: string;
  corner: string;
  columns: ReactNode[];
  rows: { head: ReactNode; cells: ReactNode[] }[];
}) {
  return (
    // "relative" keeps hidden labels inside the scrolling box, so they cannot widen the page.
    <div className="relative -mx-6 overflow-x-auto px-6" tabIndex={0} role="region" aria-label={props.label}>
      <table className="figures w-full text-right">
        <thead>
          <tr className="border-b border-line text-sm text-muted">
            <th scope="col" className="sticky left-0 bg-card py-2 pr-4 text-left font-medium">
              {props.corner}
            </th>
            {props.columns.map((c, i) => (
              <th key={i} scope="col" className="whitespace-nowrap pl-4 font-medium">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {props.rows.map((row, i) => (
            <tr key={i}>
              <th scope="row" className="sticky left-0 bg-card py-2.5 pr-4 text-left font-normal">
                {row.head}
              </th>
              {row.cells.map((cell, j) => (
                <td key={j} className="whitespace-nowrap py-2.5 pl-4">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function SensitivityTable(props: {
  data: Sensitivity;
  corner: string;
  unit: Unit;
  currency: string | null;
}) {
  const { data } = props;
  return (
    <Grid
      label={data.title}
      corner={props.corner}
      columns={data.columns.map((c) => `${percent(c)} rate`)}
      rows={data.rows.map((r, i) => ({
        head: percent(r),
        cells: data.cells[i].map((v, j) => (
          <span
            key={data.columns[j]}
            className={i === 2 && j === 2 ? "border-b-2 border-accent font-semibold" : ""}
          >
            {v === null ? "Not possible" : worth(v, props.unit, props.currency)}
            {i === 2 && j === 2 && <span className="sr-only"> (your current base case)</span>}
          </span>
        )),
      }))}
    />
  );
}
