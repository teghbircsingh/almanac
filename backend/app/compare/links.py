"""How two companies are joined on the connections map: paths, and what they have in common.

Only checked connections are used. When there is no path, the answer says so.
"""

import sqlite3
from collections import deque
from dataclasses import asdict

from ..connections.guide import KINDS
from ..connections.store import connections, entities

LONGEST, MOST = 3, 5
TRADE = ("supplies", "manufactures", "licenses")


def paths(links: list[dict], start: int, end: int, longest: int = LONGEST) -> list[list[dict]]:
    """Every route without repeats, each step being one connection. Best first.

    Best means fewest steps, then still active, then real dealings rather than competition.
    Two connections between the same pair give one route, through the stronger of them.
    """
    around: dict[int, dict[int, dict]] = {}

    def rank(link: dict) -> tuple:
        return (not link["active"], not link["direct"], link["id"])

    for link in sorted(links, key=rank):
        a, b = link["from_id"], link["to_id"]
        around.setdefault(a, {}).setdefault(b, link)
        around.setdefault(b, {}).setdefault(a, link)
    found: list[list[dict]] = []
    queue = deque([(start, (start,), ())])
    while queue:
        here, seen, steps = queue.popleft()
        if here == end:
            found.append(list(steps))
            continue
        if len(steps) < longest:
            for there, link in around.get(here, {}).items():
                if there not in seen:
                    queue.append((there, (*seen, there), (*steps, link)))
    return sorted(
        found,
        key=lambda p: (
            len(p),
            sum(not x["active"] for x in p),
            sum(not x["direct"] for x in p),
            [x["id"] for x in p],
        ),
    )


def _roles(links: list[dict], me: int) -> dict[str, set[int]]:
    """Who the company's active customers, suppliers and competitors are."""
    out: dict[str, set[int]] = {"customers": set(), "suppliers": set(), "competitors": set()}
    for link in links:
        if not link["active"] or me not in (link["from_id"], link["to_id"]):
            continue
        other = link["to_id"] if link["from_id"] == me else link["from_id"]
        if link["type"] in TRADE:
            out["customers" if link["from_id"] == me else "suppliers"].add(other)
        elif link["type"] == "competes":
            out["competitors"].add(other)
    return out


def relations(conn: sqlite3.Connection, a: str | None, b: str | None) -> dict:
    people, links = entities(conn), connections(conn)
    by_key = {e["key"]: i for i, e in people.items()}
    base = {"nodes": [], "links": [], "kinds": [asdict(k) for k in KINDS.values()], "direct": [],
            "paths": [], "more_paths": 0, "shared": {}, "missing": None}  # fmt: skip
    if a not in by_key or b not in by_key:
        return {**base, "missing": "At least one of the two is not on the connections map, so "
                                   "Almanac has not looked for a relationship. That does not mean "
                                   "there is none."}  # fmt: skip
    first, second = by_key[a], by_key[b]
    direct = [x for x in links if {x["from_id"], x["to_id"]} == {first, second}]
    routes = [p for p in paths(links, first, second) if len(p) > 1]
    # Longer chains say little, so they are shown only when there is nothing shorter.
    shortest = 2 if any(len(p) == 2 for p in routes) else LONGEST
    routes = [p for p in routes if len(p) == shortest] if not direct or shortest == 2 else []
    shown = routes[:MOST]
    used = {x["id"]: x for x in [*direct, *(x for p in shown for x in p)]}
    ids = {first, second} | {i for x in used.values() for i in (x["from_id"], x["to_id"])}
    mine, theirs = _roles(links, first), _roles(links, second)
    shared = {}
    for role in mine:
        both = sorted(mine[role] & theirs[role], key=lambda i: people[i]["name"])
        shared[role] = [{"key": people[i]["key"], "name": people[i]["name"]} for i in both]

    def route(steps: list[dict]) -> dict:
        at, stops = first, [people[first]["key"]]
        for x in steps:
            at = x["to_id"] if x["from_id"] == at else x["from_id"]
            stops.append(people[at]["key"])
        return {"stops": stops, "links": [x["key"] for x in steps],
                "indirect": any(not x["direct"] for x in steps),
                "ended": any(not x["active"] for x in steps)}  # fmt: skip

    return {
        **base, "direct": [x["key"] for x in direct], "paths": [route(p) for p in shown],
        "more_paths": len(routes) - len(shown), "shared": shared,
        "nodes": [people[i] for i in sorted(ids)],
        "links": [{k: v for k, v in x.items() if k not in ("id", "from_id", "to_id")}
                  | {"from": people[x["from_id"]]["key"], "to": people[x["to_id"]]["key"]}
                  for x in used.values()],
    }  # fmt: skip
