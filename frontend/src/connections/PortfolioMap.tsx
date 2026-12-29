import { useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { type OverlapData, type OverlapReady, type Portfolio, useApi } from "../api";
import { field } from "../components/data";
import { Card, Loading, Problem } from "../components/ui";
import { percent } from "../format";
import { Graph, type Pick } from "./Graph";
import { placeHeld } from "./layout";
import { useNarrow } from "./narrow";
import { Panel } from "./Panel";
import { ConnectionTable } from "./Table";

function Picture({ data, onCenter }: { data: OverlapReady; onCenter: (key: string) => void }) {
  const [rivals, setRivals] = useState(false);
  const [spots, setSpots] = useState<Record<string, { x: number; y: number }>>({});
  const [pick, setPick] = useState<Pick>(null);
  const [focusPanel, setFocusPanel] = useState(false);
  const narrow = useNarrow();
  const box = useRef<HTMLDivElement>(null);
  const { map, theme } = data;
  const links = useMemo(() => map.links.filter((l) => rivals || l.type !== "competes"), [map, rivals]);
  const layout = useMemo(() => placeHeld(map, narrow), [map, narrow]);
  const about = useMemo(
    () =>
      Object.fromEntries(
        map.nodes.map((n) => {
          const mine = theme.companies.find((c) => c.key === n.key);
          return [n.key, mine ? `${percent(mine.weight)} of your portfolio` : "Not in your portfolio"];
        }),
      ),
    [map, theme],
  );
  function choose(next: Pick | ((now: Pick) => Pick), focus = false) {
    setFocusPanel(focus);
    setPick(next);
  }
  const picked = pick && (pick.kind === "link" ? links : map.nodes).some((x) => x.key === pick.key);
  return (
    <>
      <p>
        {theme.companies.length} {theme.companies.length === 1 ? "company" : "companies"} on the map {theme.companies.length === 1 ? "makes" : "make"} up{" "}
        {percent(theme.weight)} of this portfolio{data.opened ? ", counting what your funds hold" : ""}. The other cards are
        suppliers and customers that at least two of them share.
      </p>
      {data.closed.length > 0 && (
        <p className="text-gold">
          Not opened: {data.closed.join(", ")}. Look inside your funds on the <Link to="/portfolio" className="underline underline-offset-4">Portfolio page</Link>, under Same bet?.
        </p>
      )}
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input type="checkbox" className="size-4 accent-accent" checked={rivals} onChange={(e) => { setRivals(e.target.checked); setPick(null); }} />
        Also show which of them compete
      </label>
      <div ref={box} className="relative overflow-hidden rounded-card border border-line bg-cream" onKeyDown={(e) => e.key === "Escape" && setPick(null)}>
        <div className="relative h-[70vh] min-h-[480px] md:h-[640px]">
          <Graph
            map={map} nodes={map.nodes} links={links} narrow={narrow} spots={spots} pick={pick} layout={layout} about={about}
            onPick={choose}
            onMove={(moved) => setSpots((now) => ({ ...now, ...moved }))}
            onResetSpots={() => setSpots({})}
            onToggle={() => {}}
          />
        </div>
        {pick && picked && (
          <Panel pick={pick} map={map} links={links} focus={focusPanel} onClose={() => setPick(null)} onPick={(next) => choose(next, true)} onCenter={onCenter} />
        )}
      </div>
      <p className="text-sm text-muted">
        {narrow
          ? "Shared suppliers are at the top, your companies in the middle, shared customers at the bottom."
          : "Shared suppliers are on the left, your companies in the middle, shared customers on the right."}{" "}
        Select a line to open the filing behind it. The map covers a small group of chip and AI companies, so a missing company or line means not
        known.
      </p>
      <Card title="The same map as a table">
        {links.length ? (
          <ConnectionTable map={map} links={links} picked={pick?.kind === "link" ? pick.key : undefined} onExplain={(key) => choose({ kind: "link", key }, true)} />
        ) : (
          <p>No defensible connection found between these companies.</p>
        )}
      </Card>
    </>
  );
}

function One({ id, onCenter }: { id: number; onCenter: (key: string) => void }) {
  const { data, error, reload } = useApi<OverlapData>(`portfolios/${id}/overlap`);
  if (!data) return error ? <Problem message={error} onRetry={reload} /> : <Loading label="Placing your companies…" />;
  if (!data.ready) return <Card><p>Unavailable. <span className="text-muted">{data.missing}</span></p></Card>;
  if (!data.theme.companies.length) {
    return (
      <Card>
        <p>
          None of your companies is on the map. It covers a small group of chip and AI companies, so this does not mean that yours
          are unconnected.{data.closed.length > 0 && ` Not opened yet: ${data.closed.join(", ")}.`}
        </p>
      </Card>
    );
  }
  return <Picture data={data} onCenter={onCenter} />;
}

/** The part of a portfolio that is on the map, with what its companies have in common. */
export function PortfolioMap({ onCenter }: { onCenter: (key: string) => void }) {
  const list = useApi<Portfolio[]>("portfolios");
  const [chosen, setChosen] = useState<number | null>(null);
  if (!list.data) return list.error ? <Problem message={list.error} onRetry={list.reload} /> : <Loading label="Loading your portfolios…" />;
  const open = list.data.filter((p) => !p.archived_at);
  const id = chosen ?? open[0]?.id;
  if (!id) {
    return <Card><p>You have no portfolio yet. <Link to="/portfolio" className="underline underline-offset-4">Create one</Link> to see it on the map.</p></Card>;
  }
  return (
    <div className="space-y-4">
      {open.length > 1 && (
        <label className="block max-w-sm font-medium">
          Portfolio
          <select className={field} value={id} onChange={(e) => setChosen(Number(e.target.value))}>
            {open.map((p) => <option key={p.id} value={p.id}>{p.name}{p.kind === "actual" ? "" : ` (${p.kind})`}</option>)}
          </select>
        </label>
      )}
      <One key={id} id={id} onCenter={onCenter} />
    </div>
  );
}
