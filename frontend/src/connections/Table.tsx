import type { Connection, ConnectionMap } from "../api";
import { Badge } from "../components/ui";
import { calendarDate } from "../format";
import { amountText, shortName } from "./words";

/** The same connections as the map, in words. */
export function ConnectionTable(props: {
  map: ConnectionMap;
  links: Connection[];
  picked: string | undefined;
  onExplain: (key: string) => void;
}) {
  const { map } = props;
  const name = (key: string) => shortName(map.nodes.find((n) => n.key === key)?.name ?? key);
  const cell = "py-3 pr-4 align-top";
  return (
    <div className="relative -mx-6 overflow-x-auto px-6" tabIndex={0} role="region" aria-label="Connections as a table">
      <table className="w-full min-w-[760px] text-left">
        <thead>
          <tr className="border-b border-line text-sm text-muted">
            {["Connection", "Type", "Disclosed amount", "Newest document", ""].map((h) => (
              <th key={h} scope="col" className="py-2 pr-4 font-medium">
                {h || <span className="sr-only">Explanation</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {props.links.map((l) => (
            <tr key={l.key} className={props.picked === l.key ? "bg-ivory" : ""}>
              <th scope="row" className={`${cell} font-medium`}>
                {name(l.from)} <span aria-hidden>{l.two_way ? "↔" : "→"}</span>
                <span className="sr-only">{l.two_way ? "and" : "to"}</span> {name(l.to)}
              </th>
              <td className={cell}>
                {map.kinds.find((k) => k.id === l.type)?.label}
                <span className="block text-sm text-muted">
                  {l.direct ? "Direct" : "Indirect"}, {l.confidence}
                </span>
                {!l.active && <Badge tone="warn">Ended</Badge>}
              </td>
              <td className={`${cell} figures`}>
                {l.amount ? amountText(l.amount) : <span className="text-muted">Not disclosed</span>}
              </td>
              <td className={`${cell} text-muted`}>
                <a href={l.evidence[0].url} target="_blank" rel="noreferrer" className="underline underline-offset-4">
                  {l.evidence[0].document}
                </a>
                <span className="block text-sm">Filed {calendarDate(l.evidence[0].filed_on)}</span>
              </td>
              <td className="py-1 align-top">
                <button
                  type="button"
                  className="min-h-11 px-2 text-sm font-medium underline underline-offset-4"
                  aria-label={`Explain ${name(l.from)} and ${name(l.to)}, ${map.kinds.find((k) => k.id === l.type)?.label.toLowerCase()}`}
                  onClick={() => props.onExplain(l.key)}
                >
                  Explain
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
