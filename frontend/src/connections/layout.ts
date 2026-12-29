import type { Connection, ConnectionMap, MapEntity, Spot } from "../api";

export type Size = { w: number; h: number };
export const sizes = (narrow: boolean): Size => (narrow ? { w: 150, h: 100 } : { w: 184, h: 84 });
const GAP = 16;

export const otherEnd = (link: Connection, key: string) => (link.from === key ? link.to : link.from);
const between = (links: Connection[], a: string, b: string) =>
  links.filter((l) => (l.from === a && l.to === b) || (l.from === b && l.to === a));

type Side = "left" | "right" | "top" | "bottom";

/** Goods flow left to right: suppliers on the left, customers on the right. */
export function sideOf(links: Connection[], center: string, key: string): Side {
  const shared = between(links, center, key);
  const trade = shared.find((l) => ["supplies", "manufactures", "licenses"].includes(l.type));
  if (trade) return trade.to === center ? "left" : "right";
  return shared.some((l) => l.type === "owns" || l.type === "invests") ? "top" : "bottom";
}

const chunk = <T,>(items: T[], size: number) =>
  Array.from({ length: Math.ceil(items.length / size) }, (_, i) => items.slice(i * size, (i + 1) * size));
const spread = (index: number, count: number, pitch: number) => (index - (count - 1) / 2) * pitch;

export function overlaps(a: Spot, b: Spot, size: Size): boolean {
  return Math.abs(a.x - b.x) < size.w + GAP / 2 && Math.abs(a.y - b.y) < size.h + GAP / 2;
}

/** Middle points of every card. Opening a company never moves the cards already there. */
export function place(map: ConnectionMap, narrow: boolean): Record<string, Spot> {
  const size = sizes(narrow);
  const across = size.w + GAP;
  const down = size.h + GAP;
  const spots: Record<string, Spot> = { [map.center]: { x: 0, y: 0 } };
  const near = map.nodes.filter((n) => n.distance === 1);
  const at = (side: Side) => near.filter((n) => sideOf(map.links, map.center, n.key) === side);

  if (narrow) {
    // Two columns above and below, with a gap between them for the lines.
    const column = size.w + 28;
    const stack = (group: MapEntity[], direction: 1 | -1) =>
      chunk(group, 2).forEach((pair, row) =>
        pair.forEach((n, i) => {
          spots[n.key] = { x: (i - 0.5) * column, y: direction * (row + 1) * down + direction * 24 };
        }),
      );
    stack([...at("left"), ...at("top")], -1);
    stack([...at("right"), ...at("bottom")], 1);
  } else {
    for (const [side, direction] of [["left", -1], ["right", 1]] as const) {
      const group = at(side);
      const rows = group.length > 5 ? Math.ceil(group.length / 2) : 5;
      const columns = chunk(group, rows);
      columns.forEach((column, c) => {
        // Neighboring columns are half a step apart, so lines pass between the cards.
        const step = columns.length > 1 ? (c % 2 ? down / 4 : -down / 4) : 0;
        column.forEach((n, i) => {
          spots[n.key] = {
            x: direction * (size.w + 60 + c * (across + 6)),
            y: spread(i, column.length, down) + step,
          };
        });
      });
    }
    const beside = Object.values(spots);
    const reach = (get: (s: Spot) => number) => [Math.min(...beside.map(get)), Math.max(...beside.map(get))];
    const [left, right] = reach((s) => s.x);
    const [high, low] = reach((s) => s.y);
    const middle = (left + right) / 2;
    for (const [side, direction, edge] of [["top", -1, high], ["bottom", 1, low]] as const) {
      const first = direction * Math.max(direction * edge + down + GAP, down * 1.4);
      chunk(at(side), 5).forEach((row, r) =>
        row.forEach((n, i) => {
          // A short row stays over the center; a long one spreads under the whole picture.
          const x = spread(i, row.length, across) + (row.length > 3 ? middle : 0);
          spots[n.key] = { x, y: first + direction * r * down };
        }),
      );
    }
  }

  // Cards further out sit beyond the company that led to them, in the first free place.
  const taken = Object.values(spots);
  for (const n of map.nodes.filter((x) => x.distance > 1)) {
    const from = spots[n.parent ?? map.center] ?? { x: 0, y: 0 };
    const sideways = !narrow && Math.abs(from.x) > size.w;
    const direction = (sideways ? from.x : from.y) < 0 ? -1 : 1;
    const outward = sideways ? across + 40 : down + 20;
    let spot = from;
    search: for (let ring = 1; ring < 60; ring++) {
      for (let step = 0; step < (narrow ? 2 : 7); step++) {
        const aside = Math.ceil(step / 2) * (step % 2 ? 1 : -1);
        spot = sideways
          ? { x: from.x + direction * outward * ring, y: from.y + aside * down }
          : {
              x: narrow ? (step - 0.5) * (size.w + 28) : from.x + aside * across,
              y: from.y + direction * outward * ring,
            };
        if (!taken.some((t) => overlaps(t, spot, size))) break search;
      }
    }
    spots[n.key] = spot;
    taken.push(spot);
  }
  return spots;
}

/** Your companies in the middle, shared suppliers on the left, shared customers on the right. */
export function placeHeld(map: ConnectionMap, narrow: boolean): Record<string, Spot> {
  const size = sizes(narrow);
  const down = size.h + GAP;
  const spots: Record<string, Spot> = {};
  const held = map.nodes.filter((n) => n.distance === 0);
  const own = new Set(held.map((n) => n.key));
  const partners = map.nodes.filter((n) => n.distance > 0);
  const supplies = (key: string) => map.links.some((l) => l.from === key && own.has(l.to) && !l.two_way);
  const [left, right] = [partners.filter((n) => supplies(n.key)), partners.filter((n) => !supplies(n.key))];
  if (narrow) {
    const rows = [left, held, right].flatMap((group) => chunk(group, 2));
    rows.forEach((pair, row) =>
      pair.forEach((n, i) => {
        spots[n.key] = { x: (i - 0.5) * (size.w + 28), y: spread(row, rows.length, down) };
      }),
    );
    return spots;
  }
  const columns = [...chunk(left, 5).reverse(), ...chunk(held, 5), ...chunk(right, 5)];
  columns.forEach((column, c) => {
    // Neighboring columns are half a step apart, so lines pass between the cards.
    const step = c % 2 ? down / 4 : -down / 4;
    column.forEach((n, i) => {
      spots[n.key] = { x: spread(c, columns.length, size.w + 80), y: spread(i, column.length, down * 1.15) + step };
    });
  });
  return spots;
}

/** Where a line from the middle of a card leaves the card. */
export function border(from: Spot, to: Spot, size: Size): Spot {
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  if (!dx && !dy) return from;
  const reach = Math.min(
    dx ? size.w / 2 / Math.abs(dx) : Infinity,
    dy ? size.h / 2 / Math.abs(dy) : Infinity,
  );
  return { x: from.x + dx * reach, y: from.y + dy * reach };
}

export type Filters = Pick<
  import("../api").MapView,
  "hidden_types" | "direct_only" | "show_ended" | "sector" | "country"
>;

/** Lines that pass the filters and can still be reached from the center. */
export function visible(map: ConnectionMap, filters: Filters) {
  const people = new Map(map.nodes.map((n) => [n.key, n]));
  const passes = (key: string) =>
    key === map.center ||
    ((!filters.sector || people.get(key)?.sector === filters.sector) &&
      (!filters.country || people.get(key)?.country === filters.country));
  const links = map.links.filter(
    (l) =>
      !filters.hidden_types.includes(l.type) &&
      (!filters.direct_only || l.direct) &&
      (filters.show_ended || l.active) &&
      passes(l.from) &&
      passes(l.to),
  );
  const reached = new Set([map.center]);
  for (let grew = true; grew; ) {
    grew = false;
    for (const l of links) {
      if (reached.has(l.from) !== reached.has(l.to)) {
        reached.add(l.from).add(l.to);
        grew = true;
      }
    }
  }
  return {
    nodes: map.nodes.filter((n) => reached.has(n.key)),
    links: links.filter((l) => reached.has(l.from)),
  };
}

/** Thickness is used only for a disclosed share of revenue or purchases. */
export function thickness(link: Connection): number {
  return link.amount?.is_share && link.amount.amount
    ? Math.min(2 + link.amount.amount / 10, 8)
    : 1.5;
}
