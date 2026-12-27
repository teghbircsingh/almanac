---
title: Connections and visual learning
note_type: design
status: active
created: 2026-12-26
updated: 2026-12-26
tags:
  - development
---
# Connections and visual learning

**In one sentence:** a map of who depends on whom, where every line can show its evidence, plus pictures that explain a company's own numbers.

**Status:** designed, not built. The full request is in [VISUAL_SPEC](specs/VISUAL_SPEC.md) (27 sections). Read only the sections you are building.

## Rules
- **No line without evidence.** Each connection links to a document and a date. "No defensible connection found" is a valid answer.
- **Unnamed customers stay unnamed.** "Customer A, 22% of revenue" is shown as an undisclosed customer, never guessed.
- **Four kinds of line, never mixed:** business (solid), indirect (dashed), statistical (dotted), and same industry (a grouping, not a line).
- **Line thickness** is used only when the company disclosed an amount.
- **Color always comes with** a label, icon or pattern. Every graph has a matching table.
- **Scenarios show direction and reasons,** never an invented price move.
- **Charts are added only where they explain better than words.** Each has a title, takeaway, units, date, source and limits.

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
**React Flow** (`@xyflow/react`), with `d3-force` for the first layout.

| Option | License | Unpacked size | Verdict |
|---|---|---|---|
| React Flow | MIT | 1.3 MB | Nodes are ordinary page elements, so our cards, keyboard focus and screen readers work |
| Cytoscape.js | MIT | 5.8 MB | Strong graph math, but drawn as one picture that screen readers cannot read |
| Sigma.js | MIT | 3.5 MB | Built for thousands of nodes, which we avoid on purpose |
| D3 alone | ISC | Small | We would have to build dragging, zoom and focus ourselves |

Licenses and sizes were read from the npm registry on 2026-12-26. Before building, confirm it works with React 19 and with the page's strict security rules. At most about 40 nodes show at once; the rest expand on request.

## Where connections come from
1. **SEC filings,** read as you research a company: customer concentration, suppliers, competitors named by the company, subsidiaries.
2. **Company press releases** and annual reports of companies that do not file with the SEC.
3. **You,** marked as added by you, with a link.

The first set is a small, hand-checked group from AI and semiconductors. Each connection is read in its document before it is added. Foreign companies without SEC data, such as SK hynix and Samsung, appear as information only.

## Views, one shared model
| View | Milestone |
|---|---|
| Network, with a table beside it | M3A |
| Two companies compared: path, correlation, differences | M3C |
| Supply chain, ecosystem, dependency | M3C |
| Your portfolio | M4 |
| What happens if, Follow the money | M7 |

## What free data cannot do
| Wish | Limit |
|---|---|
| Full supplier and customer lists | Most companies do not disclose them. The map will always have gaps |
| Money flowing between companies | Amounts are rarely disclosed, so most flows are shown without numbers |
| Units sold, customer numbers, prices per unit | Not in the SEC data feed; some can be read in filings by hand |
| News, and what the market expected before an event | No free licensed source. We use filings and official releases |
| Look-through of funds | Funds file holdings with the SEC, with a delay. Not tested yet |
| Company logos | Trademark rules vary, so ticker badges are used |

## M3A is done when
- [ ] About 12 AI and semiconductor companies are connected, each line checked in its source document
- [ ] Search, center, expand, collapse, filter, drag, zoom, full screen and the table all work, by mouse and keyboard
- [ ] Selecting a line shows a 10-second summary, details, limits and its document
- [ ] Loops, duplicates, ended relationships and unnamed customers are tested
- [ ] Metric warnings appear only when the company's own figures trigger them, and say why
- [ ] Labels are readable at 1280 and 1440 pixels wide, and on a phone
- [ ] `connections` can produce a note, ready for M3B
