import { useState } from "react";
import { type ShapesData, useApi } from "../api";
import { Card, Loading, Problem } from "../components/ui";
import { calendarDate } from "../format";
import { LinkDialog } from "./LinkDialog";
import { amountText, role, shortName } from "./words";

export const VIEWS = [
  ["network", "Network"],
  ["chain", "Supply chain"],
  ["ecosystem", "Ecosystem"],
  ["dependency", "Dependency"],
  ["portfolio", "Your portfolio"],
] as const;
export type View = (typeof VIEWS)[number][0];

const COLUMNS = [
  ["-2", "Suppliers of suppliers"],
  ["-1", "Suppliers"],
  ["0", ""],
  ["1", "Customers"],
  ["2", "Customers of customers"],
] as const;
const box = "block min-h-11 w-full rounded-xl border border-line bg-card px-3 py-2 text-left hover:border-control";

type Props = { data: ShapesData; onLink: (key: string) => void; onCenter: (key: string) => void };
const namer = (data: ShapesData) => (key: string) =>
  shortName(data.nodes.find((n) => n.key === key)?.name ?? key);

function Chain({ data, onLink }: Props) {
  const name = namer(data);
  const none = !Object.values(data.chain).some((c) => c.length);
  return (
    <Card title={`What flows through ${name(data.center)}`}>
      <p className="-mt-2 mb-4 max-w-3xl text-muted">
        Goods, manufacturing and licenses move from left to right. Money moves the other way. Select a
        company to see the evidence for that step.
      </p>
      {none ? (
        <p>No defensible connection found. The map has no current supplier or customer for this company.</p>
      ) : (
        <ol className="grid gap-4 lg:grid-cols-5">
          {COLUMNS.map(([id, title]) =>
            id === "0" ? (
              <li key={id}>
                <h3 className="mb-2 text-sm text-muted">At the center</h3>
                <p className="rounded-xl border-2 border-accent bg-card px-3 py-2 font-semibold">{name(data.center)}</p>
              </li>
            ) : (
              <li key={id}>
                <h3 className="mb-2 text-sm text-muted">{title}</h3>
                {data.chain[id].length === 0 && <p className="text-sm text-muted">None on the map</p>}
                <ul className="space-y-2">
                  {data.chain[id].map((row) => {
                    const link = data.links.find((l) => l.key === row.link);
                    return (
                      <li key={row.key}>
                        <button type="button" className={box} onClick={() => onLink(row.link)}>
                          <span className="font-medium">{name(row.key)}</span>
                          <span className="block text-sm text-muted">
                            {link && (row.via ? `${name(row.via)}: ${role(link, row.key, data.kinds).toLowerCase()}` : role(link, row.key, data.kinds))}
                          </span>
                          {link?.amount && <span className="figures block text-sm">{amountText(link.amount)}</span>}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </li>
            ),
          )}
        </ol>
      )}
    </Card>
  );
}

function Ecosystem({ data, onLink, onCenter }: Props) {
  const name = namer(data);
  return (
    <Card title={`${name(data.center)} among its neighbors`}>
      <p className="-mt-2 mb-4 max-w-3xl text-muted">
        Every named company on the map, grouped by what it does. A company with a border is connected to{" "}
        {name(data.center)}: select it for the evidence. Select any other to put it at the center.
      </p>
      <div className="grid gap-x-8 gap-y-6 md:grid-cols-2">
        {data.ecosystem.map((g) => (
          <section key={g.name}>
            <h3 className="mb-2 font-medium">{g.name}</h3>
            <ul className="flex flex-wrap gap-2">
              {g.members.map((m) =>
                m.key === data.center ? (
                  <li key={m.key} className="inline-flex min-h-11 items-center rounded-xl border-2 border-accent bg-card px-3 font-semibold">
                    {name(m.key)}
                  </li>
                ) : m.links.length ? (
                  <li key={m.key} className="flex flex-wrap gap-1">
                    {m.links.map((l) => {
                      const link = data.links.find((x) => x.key === l);
                      return (
                        <button key={l} type="button" onClick={() => onLink(l)} className="min-h-11 rounded-xl border border-control bg-card px-3 py-1 text-left hover:bg-ivory">
                          <span className="font-medium">{name(m.key)}</span>
                          <span className="block text-sm text-muted">{link && role(link, m.key, data.kinds)}</span>
                        </button>
                      );
                    })}
                  </li>
                ) : (
                  <li key={m.key}>
                    <button type="button" onClick={() => onCenter(m.key)} className="min-h-11 rounded-xl px-3 text-muted hover:bg-ivory hover:text-ink">
                      {name(m.key)}
                    </button>
                  </li>
                ),
              )}
            </ul>
          </section>
        ))}
      </div>
    </Card>
  );
}

function Dependency({ data, onLink }: Props) {
  const name = namer(data);
  const known = data.depends.filter((d) => d.share !== null);
  const unknown = data.depends.filter((d) => d.share === null);
  return (
    <Card title={`Who ${name(data.center)} depends on`}>
      <p className="-mt-2 mb-4 max-w-3xl text-muted">
        How much of {name(data.center)}'s own business goes through each partner, where a filing says so.
        A longer bar means more harm if that partner left.
      </p>
      {data.depends.length === 0 && <p>No defensible connection found.</p>}
      <ul>
        {known.map((d) => {
          const link = data.links.find((l) => l.key === d.link);
          return (
            <li key={d.link}>
              <button type="button" onClick={() => onLink(d.link)} className="grid min-h-11 w-full gap-x-4 gap-y-1 rounded-lg px-2 py-2 text-left hover:bg-ivory sm:grid-cols-[14rem_1fr_16rem] sm:items-center">
                <span className="font-medium">
                  {name(d.key)} <span className="font-normal text-muted">({d.side})</span>
                </span>
                <span aria-hidden className="h-4 rounded-[4px] bg-ivory">
                  <span className="block h-4 rounded-[4px] bg-accent" style={{ width: `${Math.min(100, d.share!)}%` }} />
                </span>
                <span className="figures text-sm">
                  {link?.amount && amountText(link.amount)}
                  {link?.evidence[0] && <span className="block text-muted">Filed {calendarDate(link.evidence[0].filed_on)}</span>}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      {unknown.length > 0 && (
        <>
          <h3 className="mt-5 mb-2 font-medium">Share not disclosed for {name(data.center)}</h3>
          <ul className="flex flex-wrap gap-2">
            {unknown.map((d) => (
              <li key={d.link}>
                <button type="button" onClick={() => onLink(d.link)} className="min-h-11 rounded-xl border border-control bg-card px-3 hover:bg-ivory">
                  {name(d.key)} <span className="text-sm text-muted">({d.side})</span>
                </button>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-sm text-muted">Not disclosed does not mean small.</p>
        </>
      )}
    </Card>
  );
}

/** The map's connections arranged by stage of supply, by industry or by dependence. */
export function Shapes(props: {
  center: string;
  view: Exclude<View, "network" | "portfolio">;
  checkedOn?: string | null;
  onCenter: (key: string) => void;
}) {
  const { data, error, reload } = useApi<ShapesData>(`connections/shapes?center=${encodeURIComponent(props.center)}`);
  const [open, setOpen] = useState<string | null>(null);
  if (!data) {
    return error ? <Problem message={error} onRetry={reload} /> : <Loading label="Arranging the connections…" />;
  }
  const Shown = { chain: Chain, ecosystem: Ecosystem, dependency: Dependency }[props.view];
  const ended = data.links.some((l) => !l.active);
  return (
    <div className="space-y-4">
      <Shown data={data} onLink={setOpen} onCenter={props.onCenter} />
      <p className="text-sm text-muted">
        From annual reports filed with the SEC{props.checkedOn && `, checked on ${calendarDate(props.checkedOn)}`}.
        A missing company does not mean there is no relationship. {ended && props.view !== "ecosystem" && "Ended connections are left out here. "}
        For a table of everything, choose Network.
      </p>
      {open && <LinkDialog set={data} id={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
