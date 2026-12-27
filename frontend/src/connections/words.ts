import type { Connection, ConnectionKind, ConnectionMap, Evidence, LinkSet } from "../api";
import { bigMoney } from "../format";
import { otherEnd } from "./layout";

export const shortName = (name: string) => name.replace(" (not named)", "");

export function amountText(e: Evidence): string {
  if (e.amount === null) return "";
  const size =
    e.unit === "percent"
      ? `${e.amount}%`
      : e.unit === "EUR"
        ? bigMoney(e.amount, null).replace(/^ /, "€")
        : bigMoney(e.amount, e.unit);
  return `${size} ${e.unit === "percent" ? "of " : ""}${e.amount_of}`;
}

/** What `key` is to the company at the other end: "Supplier", "Competitor"... */
export function role(link: Connection, key: string, kinds: ConnectionKind[]): string {
  const kind = kinds.find((k) => k.id === link.type);
  const word = (link.from === key ? kind?.into : kind?.out) ?? link.type;
  return link.active ? word : `Ended: ${word.toLowerCase()}`;
}

export function rolesOf(map: ConnectionMap, links: Connection[], key: string): string {
  const parent = map.nodes.find((n) => n.key === key)?.parent;
  if (!parent) return "";
  const shared = links.filter((l) => [l.from, l.to].includes(key) && otherEnd(l, key) === parent);
  return [...new Set(shared.map((l) => role(l, key, map.kinds)))].join(", ");
}

export function sentence(link: Connection, map: Pick<LinkSet, "nodes" | "kinds">): string {
  const name = (key: string) => shortName(map.nodes.find((n) => n.key === key)?.name ?? key);
  const kind = map.kinds.find((k) => k.id === link.type)?.label ?? link.type;
  return `${kind}: ${name(link.from)} ${link.two_way ? "and" : "to"} ${name(link.to)}`;
}
