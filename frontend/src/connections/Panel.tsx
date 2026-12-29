import { ExternalLink, X } from "lucide-react";
import { type ReactNode, useEffect, useRef } from "react";
import { Link } from "react-router";
import type { Connection, ConnectionKind, ConnectionMap } from "../api";
import { Badge, Button } from "../components/ui";
import { calendarDate } from "../format";
import type { Pick } from "./Graph";
import { otherEnd } from "./layout";
import { amountText, role, sentence, shortName } from "./words";

const CONFIDENCE = {
  confirmed: "Confirmed: a company says so in a filing",
  reported: "Reported by a reliable third party",
  inferred: "Our reasoning, not stated by a company",
};

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <h3 className="font-medium">{title}</h3>
      <div className="text-muted">{children}</div>
    </div>
  );
}

/** Everything known about one connection, with its documents. */
export function AboutLink({ link, map }: { link: Connection; map: { kinds: ConnectionKind[] } }) {
  const kind = map.kinds.find((k) => k.id === link.type);
  const amounts = link.evidence.filter((e) => e.amount !== null);
  return (
    <>
      <p className="text-[17px]">{link.summary}</p>
      <p className="flex flex-wrap gap-2">
        <Badge>{link.direct ? "Direct" : "Indirect"}</Badge>
        <Badge tone={link.confidence === "confirmed" ? "good" : "warn"}>
          {link.confidence[0].toUpperCase() + link.confidence.slice(1)}
        </Badge>
        {!link.active && <Badge tone="warn">Ended</Badge>}
      </p>
      <Part title="How much money is involved?">
        {amounts.length ? (
          amounts.map((e) => (
            <p key={e.url} className="figures">
              {amountText(e)}, for the period to {calendarDate(e.period_end)}.
            </p>
          ))
        ) : (
          <p>Not disclosed.</p>
        )}
        {link.importance && <p>{link.importance}</p>}
      </Part>
      <Part title="What to be careful about">{link.limits}</Part>
      <div>
        <h3 className="font-medium">Documents</h3>
        <ul className="space-y-3">
          {link.evidence.map((e) => (
            <li key={e.url} className="text-muted">
              <a href={e.url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-1.5 text-ink underline underline-offset-4">
                {e.document}, filed {calendarDate(e.filed_on)}
                <ExternalLink size={14} aria-hidden />
                <span className="sr-only">(opens sec.gov)</span>
              </a>
              <p>{e.summary}</p>
              <p className="text-sm">To find it, search the document for “{e.find_text}”.</p>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-sm text-muted">
          {CONFIDENCE[link.confidence]}. First seen {calendarDate(link.first_seen)}, last checked{" "}
          {calendarDate(link.last_checked)}.
        </p>
      </div>
      <details className="border-t border-line pt-2">
        <summary className="flex min-h-11 cursor-pointer items-center font-medium">Go deeper</summary>
        <div className="space-y-4 pt-1">
          {link.provides && <Part title="What does each side provide?">{link.provides}</Part>}
          {link.depends && <Part title="Who depends on whom?">{link.depends}</Part>}
          {kind && (
            <>
              <p className="rounded-xl bg-ivory px-4 py-3 text-sm">
                The rest is general reasoning about this type of connection. It does not come from
                the document.
              </p>
              <Part title="Why does it exist?">{kind.why}</Part>
              <Part title="How could one affect the other?">{kind.effect}</Part>
              <Part title="What could weaken it?">{kind.weaken}</Part>
              <Part title="What could strengthen it?">{kind.strengthen}</Part>
              <Part title="What to watch">{kind.monitor}</Part>
            </>
          )}
        </div>
      </details>
    </>
  );
}

function AboutEntity(props: {
  id: string;
  map: ConnectionMap;
  links: Connection[];
  onPick: (pick: Pick) => void;
  onCenter: (key: string) => void;
  onToggle?: (key: string) => void;
}) {
  const { map, id } = props;
  const e = map.nodes.find((n) => n.key === id);
  if (!e) return null;
  const mine = props.links.filter((l) => [l.from, l.to].includes(id));
  const facts = [e.ticker, e.sector, e.country].filter(Boolean).join(" · ");
  return (
    <>
      {facts && <p className="text-muted">{facts}</p>}
      {e.note && <p>{e.note}</p>}
      <div className="flex flex-wrap gap-2">
        {id !== map.center && e.kind !== "undisclosed" && (
          <Button onClick={() => props.onCenter(id)}>Center the map here</Button>
        )}
        {props.onToggle && id !== map.center && (e.open || e.hidden > 0) && (
          <Button tone="quiet" onClick={() => props.onToggle?.(id)}>
            {e.open ? "Close its connections" : `Show ${e.hidden} more`}
          </Button>
        )}
      </div>
      {e.company_id ? (
        <Link to={`/companies/${e.company_id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
          Open its research page
        </Link>
      ) : (
        e.ticker && (
          <p className="text-muted">
            Not downloaded yet. Search for {e.ticker} under{" "}
            <Link to="/companies" className="underline underline-offset-4">Companies</Link> to see its figures.
          </p>
        )
      )}
      <div>
        <h3 className="font-medium">Connections on the map</h3>
        <ul className="divide-y divide-line">
          {mine.map((l) => {
            const other = map.nodes.find((n) => n.key === otherEnd(l, id));
            return (
              <li key={l.key}>
                <button type="button" className="min-h-11 w-full py-2 text-left hover:underline" onClick={() => props.onPick({ kind: "link", key: l.key })}>
                  <span className="font-medium">{shortName(other?.name ?? "")}</span>{" "}
                  <span className="text-muted">{role(l, otherEnd(l, id), map.kinds)}</span>
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </>
  );
}

/** Explains whatever is chosen, beside the map or below it on a phone. */
export function Panel(props: {
  pick: NonNullable<Pick>;
  map: ConnectionMap;
  links: Connection[];
  focus: boolean;
  onClose: () => void;
  onPick: (pick: Pick) => void;
  onCenter: (key: string) => void;
  onToggle?: (key: string) => void;
}) {
  const { pick, map } = props;
  const heading = useRef<HTMLHeadingElement>(null);
  const link = pick.kind === "link" ? map.links.find((l) => l.key === pick.key) : undefined;
  const entity = pick.kind === "node" ? map.nodes.find((n) => n.key === pick.key) : undefined;
  useEffect(() => {
    if (!props.focus) return;
    heading.current?.focus({ preventScroll: true });
    heading.current?.scrollIntoView?.({ block: "center" });
  }, [pick.key, props.focus]);
  if (!link && !entity) return null;
  return (
    <section
      aria-label="Explanation"
      className="border-t border-line bg-card md:absolute md:inset-y-3 md:right-3 md:w-[360px] md:overflow-y-auto md:rounded-card md:border"
    >
      <div className="space-y-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <h2 ref={heading} tabIndex={-1} className="pt-1.5 text-xl outline-none">
            {link ? sentence(link, map) : entity?.name}
          </h2>
          <button type="button" aria-label="Close explanation" onClick={props.onClose} className="grid size-11 shrink-0 place-items-center rounded-full hover:bg-ivory">
            <X size={20} aria-hidden />
          </button>
        </div>
        {link ? (
          <AboutLink link={link} map={map} />
        ) : (
          <AboutEntity id={pick.key} {...props} />
        )}
      </div>
    </section>
  );
}
