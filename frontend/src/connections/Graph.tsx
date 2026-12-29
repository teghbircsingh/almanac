import {
  EdgeLabelRenderer,
  type Edge,
  type EdgeProps,
  Handle,
  type Node,
  type NodeProps,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useInternalNode,
  useReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/base.css";
import { CircleHelp, Maximize2, Minimize2, Minus, Plus, RotateCcw, Scan } from "lucide-react";
import { type ReactNode, useEffect, useMemo, useRef } from "react";
import type { Connection, ConnectionMap, MapEntity, Spot } from "../api";
import { border, place, sizes, thickness } from "./layout";
import { amountText, rolesOf, sentence, shortName } from "./words";

export type Pick = { kind: "link" | "node"; key: string } | null;
export const PANEL = 360;
/** Below this zoom the small text on the cards is hard to read. */
const READABLE = 0.85;

type CardData = {
  entity: MapEntity;
  center: boolean;
  role: string;
  share: string;
  faded: boolean;
  onToggle: () => void;
};
type LineData = {
  link: Connection;
  label: string;
  narrow: boolean;
  shift: number;
  faded: boolean;
};

function Card({ data, selected, width, height }: NodeProps<Node<CardData>>) {
  const { entity: e, center } = data;
  const unnamed = e.kind === "undisclosed";
  const canToggle = !center && (e.open || e.hidden > 0);
  return (
    <div
      style={{ width, height }}
      className={`flex items-stretch overflow-hidden rounded-xl border transition-opacity ${
        center ? "border-2 border-accent bg-accent text-card" : unnamed ? "border-dashed border-control bg-ivory" : "border-control bg-card"
      } ${selected ? "ring-2 ring-accent ring-offset-2 ring-offset-cream" : ""} ${data.faded ? "opacity-35" : ""}`}
    >
      {/* Lines need an anchor to start from. It is never shown. */}
      <Handle type="source" position={Position.Right} isConnectable={false} className="opacity-0" />
      <Handle type="target" position={Position.Left} isConnectable={false} className="opacity-0" />
      <div className="flex min-w-0 flex-1 flex-col justify-center pl-3 pr-2 leading-tight">
        <p className="line-clamp-3 text-[15px] font-semibold">
          {unnamed && <CircleHelp size={13} aria-hidden className="mr-1 inline align-[-1px]" />}
          {shortName(e.name)} {e.ticker && <span className="font-normal opacity-80">{e.ticker}</span>}
        </p>
        <p className={`mt-0.5 text-[13px] ${data.share ? "truncate" : "line-clamp-2"} ${center ? "" : "text-muted"}`}>
          {center ? "Center of the map" : data.role}
        </p>
        {data.share && <p className="figures truncate text-[13px] font-medium">{data.share}</p>}
      </div>
      {canToggle && (
        <button
          type="button"
          className="nodrag nopan grid w-11 shrink-0 place-items-center border-l border-line text-[13px] font-medium text-accent hover:bg-ivory"
          aria-label={e.open ? `Close ${e.name}` : `Open ${e.name}: ${e.hidden} more`}
          onClick={(event) => {
            event.stopPropagation();
            data.onToggle();
          }}
          onKeyDown={(event) => event.stopPropagation()}
        >
          {e.open ? <Minus size={16} aria-hidden /> : `+${e.hidden}`}
        </button>
      )}
    </div>
  );
}

function Line({ source, target, data, selected }: EdgeProps<Edge<LineData>>) {
  const [a, b] = [useInternalNode(source), useInternalNode(target)];
  if (!a || !b || !data) return null;
  const { link, narrow, shift } = data;
  const size = sizes(narrow);
  const middle = (n: typeof a): Spot => ({
    x: n.internals.positionAbsolute.x + size.w / 2,
    y: n.internals.positionAbsolute.y + size.h / 2,
  });
  let [from, to] = [middle(a), middle(b)];
  let path: string;
  let label: Spot;
  if (narrow && Math.abs(from.y - to.y) > size.h) {
    // On a phone, lines run down the gap between the two columns.
    const trunk = Math.abs(from.x) < 1 ? from.x : Math.abs(to.x) < 1 ? to.x : 0;
    const lane = trunk + shift / 2;
    const inLine = (p: Spot) => Math.abs(p.x - trunk) < 1;
    const end = (p: Spot, other: Spot) =>
      inLine(p)
        ? { x: lane, y: p.y + Math.sign(other.y - p.y) * (size.h / 2) }
        : { x: p.x + Math.sign(trunk - p.x) * (size.w / 2), y: p.y + shift };
    const [p, q] = [end(from, to), end(to, from)];
    // A line that ends in the middle column stops going down or up, so its arrow points that way.
    path = `M${p.x},${p.y} ${inLine(from) ? "" : `H${lane}`} V${q.y} ${inLine(to) ? "" : `H${q.x}`}`;
    [from, to] = [p, q];
    label = { x: trunk, y: (from.y + to.y) / 2 };
  } else {
    const length = Math.hypot(to.x - from.x, to.y - from.y) || 1;
    // Two lines between the same companies run side by side.
    const [ox, oy] = [(-(to.y - from.y) / length) * shift, ((to.x - from.x) / length) * shift];
    const [p, q] = [border(from, to, size), border(to, from, size)];
    [from, to] = [{ x: p.x + ox, y: p.y + oy }, { x: q.x + ox, y: q.y + oy }];
    path = `M${from.x},${from.y} L${to.x},${to.y}`;
    label = { x: (from.x + to.x) / 2, y: (from.y + to.y) / 2 };
  }
  const width = thickness(link);
  return (
    <g className={`transition-opacity ${data.faded ? "opacity-20" : ""}`}>
      <path d={path} fill="none" stroke="transparent" strokeWidth={22} />
      <path
        d={path}
        fill="none"
        className={selected ? "stroke-accent" : link.active ? "stroke-control" : "stroke-gold-soft"}
        strokeWidth={selected ? width + 1.5 : width}
        strokeDasharray={!link.active ? "2 6" : link.direct ? undefined : "8 6"}
        markerEnd={link.two_way ? undefined : `url(#${selected ? "arrow-picked" : "arrow"})`}
      />
      {selected && (
        <EdgeLabelRenderer>
          <span
            style={{ zIndex: 2000, transform: `translate(-50%, -50%) translate(${label.x}px, ${label.y}px)` }}
            className="pointer-events-none absolute rounded-full border border-accent bg-card px-3 py-0.5 text-[12px] font-medium"
          >
            {data.label}
          </span>
        </EdgeLabelRenderer>
      )}
    </g>
  );
}

const nodeTypes = { card: Card };
const edgeTypes = { line: Line };

function Tool(props: { label: string; onClick: () => void; children: ReactNode; pressed?: boolean }) {
  return (
    <button
      type="button"
      title={props.label}
      aria-label={props.label}
      aria-pressed={props.pressed}
      onClick={props.onClick}
      className="grid size-11 place-items-center rounded-full border border-control bg-card hover:bg-ivory"
    >
      {props.children}
    </button>
  );
}

type Props = {
  map: ConnectionMap;
  nodes: MapEntity[];
  links: Connection[];
  narrow: boolean;
  full?: boolean;
  spots: Record<string, Spot>;
  pick: Pick;
  onPick: (pick: Pick | ((now: Pick) => Pick)) => void;
  onMove: (spots: Record<string, Spot>) => void;
  onResetSpots: () => void;
  onToggle: (key: string) => void;
  onFull?: () => void;
  /** Places and a line of text for each card, for maps without a company in the middle. */
  layout?: Record<string, Spot>;
  about?: Record<string, string>;
};

function Flow(props: Props) {
  const { map, narrow, pick, full = false } = props;
  const flow = useReactFlow();
  const frame = useRef<HTMLDivElement>(null);
  const size = sizes(narrow);
  const automatic = useMemo(() => props.layout ?? place(map, narrow), [props.layout, map, narrow]);
  const spot = (key: string) => props.spots[key] ?? automatic[key] ?? { x: 0, y: 0 };

  // Choosing something fades whatever is not connected to it.
  const near = new Set<string>();
  for (const l of props.links) {
    const chosen = pick?.kind === "link" ? l.key === pick.key : pick && [l.from, l.to].includes(pick.key);
    if (chosen) near.add(l.key).add(`@${l.from}`).add(`@${l.to}`);
  }
  if (pick?.kind === "node") near.add(`@${pick.key}`);

  const nodes: Node<CardData>[] = props.nodes.map((e) => {
    const role = props.about?.[e.key] ?? rolesOf(map, props.links, e.key);
    const parent = map.nodes.find((n) => n.key === e.parent);
    const amount = props.links.find(
      (l) => l.amount?.is_share && [l.from, l.to].includes(e.key) && [l.from, l.to].includes(e.parent ?? ""),
    )?.amount;
    const at = spot(e.key);
    return {
      id: e.key,
      type: "card",
      position: { x: at.x - size.w / 2, y: at.y - size.h / 2 },
      width: size.w,
      height: size.h,
      // Given, not measured: a redraw at the wrong moment would lose the measurement and every line.
      handles: [
        { type: "source", position: Position.Right, x: size.w, y: size.h / 2, width: 1, height: 1 },
        { type: "target", position: Position.Left, x: 0, y: size.h / 2, width: 1, height: 1 },
      ],
      selected: pick?.kind === "node" && pick.key === e.key,
      ariaLabel: [
        e.name,
        role && (parent ? `${role} (${parent.name})` : role),
        amount && amountText(amount),
        e.hidden > 0 && `${e.hidden} more not shown`,
      ].filter(Boolean).join(". "),
      data: {
        entity: e,
        center: e.key === map.center,
        role: parent && e.distance > 1 ? `${role} · ${parent?.name}` : role,
        share: amount ? `${amount.amount}% of ${amount.amount_of?.replace(/^.*?'s /, "")}` : "",
        faded: !!pick && !near.has(`@${e.key}`),
        onToggle: () => props.onToggle(e.key),
      },
    };
  });
  const edges: Edge<LineData>[] = props.links.map((l) => {
    const pair = props.links.filter((o) => [o.from, o.to].sort().join() === [l.from, l.to].sort().join());
    // Measured in one direction, so lines drawn opposite ways still sit apart.
    const lane = (pair.indexOf(l) - (pair.length - 1) / 2) * 14 * (l.from < l.to ? 1 : -1);
    return {
      id: l.key,
      type: "line",
      ariaRole: "button",
      source: l.from,
      target: l.to,
      selected: pick?.kind === "link" && pick.key === l.key,
      ariaLabel: `${sentence(l, map)}. ${l.summary}`,
      data: {
        link: l,
        label: map.kinds.find((k) => k.id === l.type)?.label ?? l.type,
        narrow,
        shift: lane,
        faded: !!pick && !near.has(l.key),
      },
    };
  });

  const fit = (duration = 300) => {
    const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (narrow) {
      // Fitting everything on a phone would make the words too small to read.
      const width = frame.current?.clientWidth ?? 340;
      void flow.setCenter(0, 0, { zoom: Math.min(1, width / (size.w * 2 + 44)), duration: calm ? 0 : duration });
    } else void flow.fitView({ padding: { top: "20px", left: "20px", right: "20px", bottom: "20px" }, maxZoom: 1.1, minZoom: 0.35, duration: calm ? 0 : duration });
  };
  const opened = useRef<string[]>([]);
  /** After a change: everything if it stays readable, otherwise the company just opened. */
  const follow = () => {
    const open = props.nodes.filter((n) => n.open && n.key !== map.center).map((n) => n.key);
    const fresh = open.find((k) => !opened.current.includes(k));
    opened.current = open;
    const xs = props.nodes.map((n) => spot(n.key).x);
    const ys = props.nodes.map((n) => spot(n.key).y);
    const zoom = Math.min(
      (frame.current?.clientWidth ?? 0) / (Math.max(...xs) - Math.min(...xs) + size.w + 40),
      (frame.current?.clientHeight ?? 0) / (Math.max(...ys) - Math.min(...ys) + size.h + 40),
    );
    if (!fresh || (!narrow && zoom >= READABLE)) return fit();
    const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    // On a phone the new cards can be far up the column, so go to them.
    const at = spot((narrow && props.nodes.find((n) => n.parent === fresh)?.key) || fresh);
    void flow.setCenter(narrow ? 0 : at.x, at.y, {
      zoom: narrow ? flow.getZoom() : 0.95,
      duration: calm ? 0 : 300,
    });
  };
  const shape = `${map.center}|${props.nodes.map((n) => n.key).join()}|${narrow}|${full}`;
  useEffect(() => {
    const timer = setTimeout(follow, 150); // once the new size is known
    return () => clearTimeout(timer);
  }, [shape]);

  // Slide the map when the explanation would cover what was chosen.
  useEffect(() => {
    const width = frame.current?.clientWidth ?? 0;
    if (!pick || narrow || !width) return;
    const link = props.links.find((l) => l.key === pick.key);
    const ends = pick.kind === "node" ? [pick.key] : link ? [link.from, link.to] : [];
    const view = flow.getViewport();
    const right = Math.max(...ends.map((k) => (spot(k).x + size.w / 2) * view.zoom + view.x));
    const over = right - (width - PANEL - 24);
    if (over > 0) void flow.setViewport({ ...view, x: view.x - over }, { duration: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? 0 : 250 });
  }, [pick?.key]);

  return (
    <div className="absolute inset-0 flex flex-col">
      <svg aria-hidden className="absolute size-0">
        <defs>
          {(["arrow", "arrow-picked"] as const).map((id) => (
            <marker key={id} id={id} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="11" markerHeight="11" markerUnits="userSpaceOnUse" orient="auto-start-reverse">
              <path d="M0,0 L10,5 L0,10 z" className={id === "arrow" ? "fill-muted" : "fill-accent"} />
            </marker>
          ))}
        </defs>
      </svg>
      <div ref={frame} className="min-h-0 flex-1">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        forceColorMode="light"
        minZoom={0.3}
        maxZoom={2}
        zoomOnScroll={full}
        preventScrolling={full}
        zoomOnDoubleClick={false}
        nodesConnectable={false}
        selectNodesOnDrag={false}
        deleteKeyCode={null}
        selectionKeyCode={null}
        multiSelectionKeyCode={null}
        elevateNodesOnSelect={false}
        aria-label="Map of connections"
        onPaneClick={() => props.onPick(null)}
        onNodesChange={(changes) => {
          const moved: Record<string, Spot> = {};
          for (const c of changes) {
            if (c.type === "position" && c.position) {
              moved[c.id] = { x: c.position.x + size.w / 2, y: c.position.y + size.h / 2 };
            }
            if (c.type === "select") {
              props.onPick((now) =>
                c.selected ? { kind: "node", key: c.id } : now?.kind === "node" && now.key === c.id ? null : now,
              );
            }
          }
          if (Object.keys(moved).length) props.onMove(moved);
        }}
        onEdgesChange={(changes) => {
          for (const c of changes) {
            if (c.type === "select") {
              props.onPick((now) =>
                c.selected ? { kind: "link", key: c.id } : now?.kind === "link" && now.key === c.id ? null : now,
              );
            }
          }
        }}
        ariaLabelConfig={{
          "node.a11yDescription.default":
            "Press Enter to read about this company. Then use the arrow keys to move it, and Escape to let go.",
          "edge.a11yDescription.default": "Press Enter to read about this connection, and Escape to let go.",
        }}
      />
      </div>
      <div className="flex gap-2 border-t border-line p-2.5">
        <Tool label="Zoom in" onClick={() => void flow.zoomIn({ duration: 150 })}><Plus size={18} aria-hidden /></Tool>
        <Tool label="Zoom out" onClick={() => void flow.zoomOut({ duration: 150 })}><Minus size={18} aria-hidden /></Tool>
        <Tool label={narrow ? "Back to the center" : "Fit everything"} onClick={() => fit()}><Scan size={18} aria-hidden /></Tool>
        {Object.keys(props.spots).length > 0 && (
          <Tool label="Put cards back in place" onClick={props.onResetSpots}><RotateCcw size={18} aria-hidden /></Tool>
        )}
        {props.onFull && <Tool label={full ? "Leave full screen" : "Full screen"} pressed={full} onClick={props.onFull}>
          {full ? <Minimize2 size={18} aria-hidden /> : <Maximize2 size={18} aria-hidden />}
        </Tool>}
      </div>
    </div>
  );
}

export function Graph(props: Props) {
  return (
    <ReactFlowProvider>
      <Flow {...props} />
    </ReactFlowProvider>
  );
}
