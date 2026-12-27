"""Other ways to look at the same connections: by stage of supply, by industry, by dependence.

Nothing new is stored. Each view arranges the checked connections of the map in another way.
"""

import sqlite3
from dataclasses import asdict

from .guide import KINDS
from .store import connections, entities

TRADE = ("supplies", "manufactures", "licenses")


def _public(link: dict, people: dict[int, dict]) -> dict:
    return {k: v for k, v in link.items() if k not in ("id", "from_id", "to_id")} | {
        "from": people[link["from_id"]]["key"], "to": people[link["to_id"]]["key"],
    }  # fmt: skip


def _share(link: dict) -> float | None:
    amount = link["amount"]
    return amount["amount"] if amount and amount["is_share"] else None


def _chain(trade: list[dict], me: int) -> dict[int, list[tuple[int, dict]]]:
    """Two steps back and two steps on. A company appears once on each side at most."""
    out: dict[int, list[tuple[int, dict]]] = {}
    for direction in (-1, 1):
        near, far = ("to_id", "from_id") if direction < 0 else ("from_id", "to_id")
        seen, level = {me}, [me]
        for step in (1, 2):
            found = []
            for here in level:
                for link in trade:
                    if link[near] == here and link[far] not in seen:
                        seen.add(link[far])
                        found.append((link[far], link))
            out[direction * step] = found
            level = [i for i, _ in found]
    return out


def shapes(conn: sqlite3.Connection, center: str) -> dict | None:
    people = entities(conn)
    me = next((i for i, e in people.items() if e["key"] == center), None)
    if me is None:
        return None
    links = connections(conn)
    trade = [x for x in links if x["type"] in TRADE and x["active"]]
    trade.sort(key=lambda x: (-(_share(x) or 0), x["id"]))
    used: dict[int, dict] = {}

    def row(i: int, link: dict) -> dict:
        used[link["id"]] = link
        other = link["to_id"] if link["from_id"] == i else link["from_id"]
        return {"key": people[i]["key"], "link": link["key"],
                "via": None if other == me else people[other]["key"]}  # fmt: skip

    chain = {str(k): [row(i, x) for i, x in v] for k, v in _chain(trade, me).items()}

    mine = [x for x in links if me in (x["from_id"], x["to_id"])]
    used |= {x["id"]: x for x in mine}
    beside: dict[int, list[str]] = {}
    for x in mine:
        other = x["to_id"] if x["from_id"] == me else x["from_id"]
        beside.setdefault(other, []).append(x["key"])
    groups: dict[str, list[dict]] = {}
    for i, e in people.items():
        if e["kind"] != "undisclosed":
            groups.setdefault(e["sector"] or "Other", []).append(
                {"key": e["key"], "links": beside.get(i, [])}
            )
    for members in groups.values():
        members.sort(key=lambda m: (m["key"] != center, not m["links"], m["key"]))
    home = people[me]["sector"] or "Other"
    ecosystem = [{"name": name, "members": groups[name]}
                 for name in sorted(groups, key=lambda n: (n != home, n))]  # fmt: skip

    depends = []
    for x in mine:
        if x["type"] not in TRADE or not x["active"]:
            continue
        selling = x["from_id"] == me
        amount = x["amount"]
        share = _share(x)
        # A share describes one side: 22% of NVIDIA's sales says nothing about the customer.
        about_me = share is not None and people[me]["name"].lower() in amount["amount_of"].lower()
        depends.append({"key": people[x["to_id"] if selling else x["from_id"]]["key"],
                        "link": x["key"], "side": "customer" if selling else "supplier",
                        "share": share if about_me else None})  # fmt: skip
    depends.sort(key=lambda d: (d["share"] is None, -(d["share"] or 0), d["key"]))
    keys = {center} | {m["key"] for g in ecosystem for m in g["members"]}
    keys |= {people[i]["key"] for x in used.values() for i in (x["from_id"], x["to_id"])}
    return {
        "center": center, "chain": chain, "ecosystem": ecosystem, "depends": depends,
        "nodes": [e for e in people.values() if e["key"] in keys],
        "links": [_public(x, people) for x in used.values()],
        "kinds": [asdict(k) for k in KINDS.values()],
    }  # fmt: skip
