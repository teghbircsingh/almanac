---
title: Connections and visual learning
note_type: design
status: active
created: 2026-12-26
updated: 2026-12-28
tags:
  - development
---
# Connections and visual learning

**In one sentence:** a map of who depends on whom, where every line can show its evidence, plus pictures that explain a company's own numbers.

**Status:** the first map (M3A) is built. Other views are planned. The full request is in [VISUAL_SPEC](specs/VISUAL_SPEC.md) (27 sections). Read only the sections you are building.

## Rules
- **No line without evidence.** Each connection links to a document and a date. "No defensible connection found" is a valid answer.
- **Unnamed customers stay unnamed.** "Customer A, 22% of revenue" is shown as an undisclosed customer, never guessed.
- **Four kinds of line, never mixed:** business (solid), indirect (dashed), statistical (dotted), and same industry (a grouping, not a line).
- **Line thickness** is used only when the company disclosed an amount.
- **Color always comes with** a label, icon or pattern. Every graph has a matching table.
- **Scenarios show direction and reasons,** never an invented price move.
- **Charts are added only where they explain better than words.** Each has a title, takeaway, units, date, source and limits.

## How the map works
- **Page:** Connections in the menu, or the link on a company's Overview tab.
- **Placement:** suppliers left, customers right, owners and investments above, competitors below. On a phone, suppliers and owners are above and the rest below.
- **Opening a company** adds its connections further out. Cards already there do not move.
- **Keyboard:** Tab to a card or line, Enter to read it, arrow keys to move a card, Escape to close.
- **Code:** `backend/app/connections/` (`starter.json` data, `store.py` loading, `walk.py` walking, `views.py` saved maps, `guide.py` general explanations, `notes.py` note text) and `frontend/src/connections/` (`layout.ts` placement, `Graph.tsx`, `Panel.tsx`, `Table.tsx`).

## The first set
Checked on 2026-12-26 in 13 annual reports filed with the SEC: 64 connections with 69 pieces of evidence, between 44 companies and undisclosed customers. The 12 companies researched are NVIDIA, AMD, Intel, TSMC, Micron, Broadcom, Arm, ASML, Super Micro, Arista, Microsoft and Meta.

| Choice | Why |
|---|---|
| No line from ASML to TSMC | Neither report names the other as supplier or customer |
| No chip suppliers for Microsoft or Meta from their own reports | They do not name them. Lines come from the suppliers' reports |
| Arista's Microsoft and Meta lines use 2024 shares | The 2025 report gives 26% and 16% without names, so we do not match them up |
| NVIDIA's OpenAI investment is missing | It was not final in the report |
| Two lines are marked as ended | Customers of AMD (2023) and Micron (2025) that later reports no longer list |

## Data model
Added by migration `0003` in M3A. SQLite is enough: no graph database.

| Table | Holds |
|---|---|
| `entities` | Anything on the map: company, product, technology, commodity, theme, economic factor, or undisclosed party. Links to `companies` when we have its financials |
| `connections` | From, to, type, direction, description, direct or indirect, confidence, whether still active, first seen, last checked, limits |
| `connection_evidence` | Source link, document, filing date, reporting period, a short summary, and any disclosed amount with its unit. A connection may have several |
| `saved_views` | A map layout the user saved |

- A new report adds evidence. It never overwrites the old, so ended relationships stay visible as ended.
- **Confidence:** confirmed (a company says so in a filing), reported (a reliable third party says so), inferred (our reasoning, shown as such).
- Correlations and shared industry are worked out from prices and industry codes when asked, not stored as connections.
- The empty `relationships` table from `0001` links only companies and allows one source each. `0003` replaces it.
- Walking the map keeps a list of places already visited, so loops end and nothing is counted twice.

## Graph library
**React Flow** (`@xyflow/react`). Placement is our own code, not `d3-force`: see [decision 29](DECISIONS.md).

| Option | License | Unpacked size | Verdict |
|---|---|---|---|
| React Flow | MIT | 1.3 MB | Nodes are ordinary page elements, so our cards, keyboard focus and screen readers work |
| Cytoscape.js | MIT | 5.8 MB | Strong graph math, but drawn as one picture that screen readers cannot read |
| Sigma.js | MIT | 3.5 MB | Built for thousands of nodes, which we avoid on purpose |
| D3 alone | ISC | Small | We would have to build dragging, zoom and focus ourselves |

Licenses and sizes were read from the npm registry on 2026-12-26. It works with React 19 and the page's strict security rules. At most about 40 nodes show at once; the rest expand on request.

## Where connections come from
1. **SEC filings,** read as you research a company: customer concentration, suppliers, competitors named by the company, subsidiaries.
2. **Company press releases** and annual reports of companies that do not file with the SEC.
3. **You,** marked as added by you, with a link.

The first set is a small, hand-checked group from AI and semiconductors. Each connection is read in its document before it is added. Foreign companies without SEC data, such as SK hynix and Samsung, appear as information only.

## Views, one shared model
| View | Milestone |
|---|---|
| Network, with a table beside it | M3A |
| Two companies compared: path, correlation, differences | M3C ✓ |
| Supply chain, ecosystem, dependency | M3C ✓ |
| Your portfolio: companies you hold, also through funds, and the partners they share | M4E ✓ |
| What happens if, Follow the money | M7 |

## What free data cannot do
| Wish | Limit |
|---|---|
| Full supplier and customer lists | Most companies do not disclose them. The map will always have gaps |
| Money flowing between companies | Amounts are rarely disclosed, so most flows are shown without numbers |
| Units sold, customer numbers, prices per unit | Not in the SEC data feed; some can be read in filings by hand |
| News, and what the market expected before an event | No free licensed source. We use filings and official releases |
| Fresh look inside funds | Funds file their holdings with the SEC once a quarter, about 60 days later |
| Company logos | Trademark rules vary, so ticker badges are used |

## M3A is done when
- [x] About 12 AI and semiconductor companies are connected, each line checked in its source document
- [x] Search, center, expand, collapse, filter, drag, zoom, full screen and the table all work, by mouse and keyboard
- [x] Selecting a line shows a 10-second summary, details, limits and its document
- [x] Loops, duplicates, ended relationships and unnamed customers are tested
- [x] Metric warnings appear only when the company's own figures trigger them, and say why
- [x] Labels are readable at 1280 and 1440 pixels wide, and on a phone
- [x] `connections` can produce a note, ready for M3B
