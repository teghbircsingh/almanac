import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import type { Connection, ConnectionMap, MapEntity } from "./api";
import { overlaps, place, sideOf, sizes, thickness, visible } from "./connections/layout";
import { amountText } from "./connections/words";
import { Connections } from "./pages/Connections";

const entity = (key: string, over: Partial<MapEntity> = {}): MapEntity => ({
  key,
  name: key.toUpperCase(),
  kind: "company",
  ticker: null,
  sector: "Chips",
  country: "United States",
  note: null,
  company_id: null,
  distance: 1,
  parent: "mid",
  open: false,
  hidden: 0,
  ...over,
});
const link = (from: string, type: string, to: string, over: Partial<Connection> = {}): Connection => ({
  key: `${from}:${type}:${to}`,
  from,
  to,
  type,
  two_way: type === "competes",
  direct: type !== "competes",
  confidence: "confirmed",
  active: true,
  summary: `Summary of ${from} and ${to}.`,
  provides: null,
  depends: null,
  importance: null,
  limits: "The amount is not disclosed.",
  first_seen: "2026-02-01",
  last_checked: "2026-12-26",
  added_by: "almanac",
  evidence: [
    {
      publisher: "Mid",
      document: "Mid 10-K",
      url: "https://www.sec.gov/example",
      filed_on: "2026-02-01",
      period_end: "2025-12-31",
      summary: "Names it.",
      find_text: "exact words",
      amount: null,
      unit: null,
      amount_of: null,
      is_share: 0,
    },
  ],
  amount: null,
  ...over,
});
const kind = (id: string, label: string, out: string, into: string) => ({
  id, label, out, into, direct: id !== "competes", two_way: id === "competes",
  why: "Why text.", effect: "Effect text.", weaken: "Weaken text.", strengthen: "Strengthen text.", monitor: "Watch text.",
});
const big = { ...link("mid", "supplies", "buyer").evidence[0], amount: 22, unit: "percent" as const, amount_of: "Mid's revenue", is_share: 1 };
const map: ConnectionMap = {
  center: "mid",
  most: 40,
  left_out: 0,
  nodes: [
    entity("mid", { distance: 0, parent: null, open: true }),
    entity("maker", { country: "Taiwan", hidden: 2 }),
    entity("buyer", { kind: "undisclosed", name: "Largest customer (not named)", sector: null, country: null }),
    entity("rival"),
  ],
  links: [
    link("maker", "manufactures", "mid"),
    link("mid", "supplies", "buyer", { evidence: [big], amount: big, active: false }),
    link("mid", "competes", "rival"),
  ],
  kinds: [
    kind("supplies", "Supply", "Customer", "Supplier"),
    kind("manufactures", "Chip making", "Its chip customer", "Makes its chips"),
    kind("competes", "Competition", "Competitor", "Competitor"),
  ],
};
const none = { hidden_types: [], direct_only: false, show_ended: true, sector: "", country: "" };

describe("layout", () => {
  const crowd: ConnectionMap = {
    ...map,
    nodes: [
      map.nodes[0],
      ...Array.from({ length: 9 }, (_, i) => entity(`s${i}`)),
      ...Array.from({ length: 7 }, (_, i) => entity(`c${i}`)),
      ...Array.from({ length: 8 }, (_, i) => entity(`r${i}`)),
    ],
    links: [
      ...Array.from({ length: 9 }, (_, i) => link(`s${i}`, "supplies", "mid")),
      ...Array.from({ length: 7 }, (_, i) => link("mid", "supplies", `c${i}`)),
      ...Array.from({ length: 8 }, (_, i) => link("mid", "competes", `r${i}`)),
    ],
  };
  const opened: ConnectionMap = {
    ...crowd,
    nodes: [
      ...crowd.nodes,
      ...["s0", "c6", "r3"].flatMap((parent) =>
        Array.from({ length: 5 }, (_, i) => entity(`${parent}-${i}`, { distance: 2, parent })),
      ),
    ],
  };

  test.each([false, true])("no two cards overlap (phone: %s)", (narrow) => {
    const spots = Object.values(place(opened, narrow));
    expect(spots).toHaveLength(opened.nodes.length);
    const hits = spots.flatMap((a, i) => spots.slice(i + 1).filter((b) => overlaps(a, b, sizes(narrow))));
    expect(hits).toEqual([]);
  });

  test("opening a company does not move the cards already there", () => {
    expect(place(opened, false)).toMatchObject(place(crowd, false));
  });

  test("suppliers go left, customers right, rivals below", () => {
    expect(["maker", "buyer", "rival"].map((k) => sideOf(map.links, "mid", k))).toEqual(["left", "right", "bottom"]);
  });

  test("only a disclosed share makes a line thicker", () => {
    expect(thickness(map.links[0])).toBe(1.5);
    expect(thickness(map.links[1])).toBeCloseTo(4.2);
    const dollars = { ...big, amount: 5e9, unit: "USD" as const, is_share: 0 };
    expect(thickness({ ...map.links[1], amount: dollars })).toBe(1.5);
    expect(amountText(dollars)).toMatch(/^\$5 billion/);
    expect(amountText({ ...dollars, unit: "EUR" })).toMatch(/^€5 billion/);
  });

  test("a company that can no longer be reached is hidden with its connections", () => {
    const chain = {
      ...map,
      nodes: [...map.nodes, entity("far", { distance: 2, parent: "maker" })],
      links: [...map.links, link("far", "supplies", "maker")],
    };
    const left = visible(chain, { ...none, hidden_types: ["manufactures"] });
    expect(left.nodes.map((n) => n.key)).toEqual(["mid", "buyer", "rival"]);
    expect(visible(chain, { ...none, country: "Taiwan" }).nodes.map((n) => n.key)).toEqual(["mid", "maker"]);
  });
});

describe("page", () => {
  let asked: string[] = [];
  let posted: unknown[] = [];
  let views: { id: number; name: string; created_at: string; state: unknown }[] = [];
  beforeEach(() => {
    asked = [];
    posted = [];
    views = [];
    vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
    vi.stubGlobal("DOMMatrixReadOnly", class { m22 = 1; });
    vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
      asked.push(url);
      if (url.startsWith("/api/connections/map")) return Response.json(map);
      if (url.startsWith("/api/connections/views")) {
        if (init?.method === "POST") {
          const body = JSON.parse(String(init.body));
          posted.push(body);
          views = [{ id: 1, created_at: "2026-12-26", ...body }];
        }
        if (init?.method === "DELETE") views = [];
        return Response.json(views);
      }
      return Response.json({
        entities: [
          { key: "mid", name: "Mid Corp", ticker: "MID", sector: null, connections: 3 },
          { key: "maker", name: "Maker Ltd", ticker: "MKR", sector: null, connections: 1 },
        ],
        total: 3,
        checked_on: "2026-12-26",
      });
    });
  });
  afterEach(cleanup);
  const open = async () => {
    render(<MemoryRouter initialEntries={["/connections?center=mid"]}><Connections /></MemoryRouter>);
    return within(await screen.findByRole("region", { name: "Connections as a table" }));
  };

  test("the table lists every connection, with ended and undisclosed in words", async () => {
    const table = await open();
    expect(table.getAllByRole("row")).toHaveLength(4);
    expect(table.getByText("Ended")).toBeTruthy();
    expect(table.getByText("22% of Mid's revenue")).toBeTruthy();
    expect(table.getAllByText("Not disclosed")).toHaveLength(2);
  });

  test("Explain opens the reasons and the document, and moves the keyboard there", async () => {
    const table = await open();
    await userEvent.click(table.getByRole("button", { name: /Explain MAKER/ }));
    const panel = within(screen.getByRole("region", { name: "Explanation" }));
    expect(document.activeElement?.textContent).toBe("Chip making: MAKER to MID");
    expect(panel.getByText("Summary of maker and mid.")).toBeTruthy();
    expect(panel.getByRole("link", { name: /Mid 10-K/ }).getAttribute("href")).toBe("https://www.sec.gov/example");
    expect(panel.getByText(/exact words/)).toBeTruthy();
    expect(panel.getByText(/general reasoning/)).toBeTruthy();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("region", { name: "Explanation" })).toBeNull();
  });

  test("filters change the table too, and can be cleared", async () => {
    const table = await open();
    await userEvent.click(screen.getByRole("button", { name: "Competition" }));
    await userEvent.click(screen.getByLabelText("Show ended"));
    expect(table.getAllByRole("row")).toHaveLength(2);
    await userEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(table.getAllByRole("row")).toHaveLength(4);
  });

  test("searching puts another company at the center", async () => {
    await open();
    await userEvent.type(screen.getByRole("searchbox"), "mkr{Enter}");
    await waitFor(() => expect(asked.some((u) => u.includes("center=maker"))).toBe(true));
    await userEvent.type(screen.getByRole("searchbox"), "nobody");
    expect(screen.getByText(/Not on the map yet/)).toBeTruthy();
  });

  test("a map can be saved with its filters, opened and deleted", async () => {
    await open();
    await userEvent.click(screen.getByLabelText("Direct only"));
    await userEvent.type(screen.getByLabelText("Name for the current map"), "Chips{Enter}");
    expect(await screen.findByText("Saved “Chips”.")).toBeTruthy();
    expect(posted[0]).toMatchObject({ name: "Chips", state: { center: "mid", opened: [], direct_only: true } });
    await userEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    await userEvent.click(screen.getByRole("button", { name: "Open Chips" }));
    expect((screen.getByLabelText("Direct only") as HTMLInputElement).checked).toBe(true);
    await userEvent.click(screen.getByRole("button", { name: "Delete Chips" }));
    expect(await screen.findByText("Deleted “Chips”.")).toBeTruthy();
  });

  test("full screen keeps the keyboard on the map until Escape", async () => {
    await open();
    await userEvent.click(screen.getByRole("button", { name: "Full screen" }));
    expect(document.querySelectorAll("[inert]").length).toBeGreaterThan(0);
    await userEvent.keyboard("{Escape}");
    expect(document.querySelectorAll("[inert]")).toHaveLength(0);
  });
});
