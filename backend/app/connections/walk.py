"""Walks outwards from one company, opening only the ones asked for.

A list of places already visited means loops end, and nothing is shown or counted twice.
"""

import sqlite3
from collections import deque
from dataclasses import asdict

from .guide import KINDS
from .store import connections, entities

MOST_NODES = 40


def _weight(link: dict) -> tuple:
    """Most relevant first: still active, then direct, then the largest disclosed share."""
    amount = link["amount"]
    share = amount["amount"] if amount and amount["is_share"] else 0
    return (not link["active"], not link["direct"], -share, link["id"])


def surroundings(
    conn: sqlite3.Connection, center: str, opened: list[str] | None = None, most: int = MOST_NODES
) -> dict | None:
    people = entities(conn)
    by_key = {e["key"]: i for i, e in people.items()}
    if center not in by_key:
        return None
    around: dict[int, list[dict]] = {i: [] for i in people}
    for link in sorted(connections(conn), key=_weight):
        around[link["from_id"]].append(link)
        around[link["to_id"]].append(link)

    start = by_key[center]
    wanted = {start} | {by_key[k] for k in opened or [] if k in by_key}
    distance, parent = {start: 0}, {start: None}
    expanded, left_out = set(), set()
    queue = deque([start])
    while queue:
        here = queue.popleft()
        if here not in wanted:
            continue
        expanded.add(here)
        for link in around[here]:
            there = link["to_id"] if link["from_id"] == here else link["from_id"]
            if there in distance:
                continue
            if len(distance) >= most:
                left_out.add(there)
                continue
            distance[there], parent[there] = distance[here] + 1, here
            queue.append(there)

    # Only lines that touch an opened company, so neighbors do not bury the picture.
    shown = {
        link["id"]: link for i in expanded for link in around[i]
        if link["from_id"] in distance and link["to_id"] in distance
    }  # fmt: skip
    nodes = []
    for i, steps in distance.items():
        beyond = {x for link in around[i] for x in (link["from_id"], link["to_id"])} - {i}
        nodes.append(people[i] | {
            "distance": steps, "parent": people[parent[i]]["key"] if parent[i] else None,
            "open": i in expanded, "hidden": len(beyond - set(distance)),
        })  # fmt: skip
    return {
        "center": center, "nodes": nodes, "left_out": len(left_out), "most": most,
        "links": [
            {k: v for k, v in link.items() if k not in ("id", "from_id", "to_id")}
            | {"from": people[link["from_id"]]["key"], "to": people[link["to_id"]]["key"]}
            for link in sorted(shown.values(), key=_weight)
        ],
        "kinds": [asdict(k) for k in KINDS.values()],
    }  # fmt: skip
