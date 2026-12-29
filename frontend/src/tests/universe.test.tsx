import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { Universe } from "@/components/universe/universe";
import * as sample from "@/samples";
import { show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);
// The map itself needs a real browser to measure; its placement rules are tested in map.test.ts
vi.mock("@/components/universe/map", () => ({
  TrustMap: (p: { nodes: unknown[]; edges: unknown[]; newNodes: Set<string> }) => <><p>map of {p.nodes.length} items, {p.newNodes.size} new</p><p>{p.edges.length} lines</p></>,
}));

const answers = {
  "GET /api/overview": sample.overview, "GET /api/graph": sample.graph, "GET /api/graph?planned=true": sample.planned,
  "GET /api/graph?at=2026-08-01T23:59:59Z": { ...sample.graph, nodes: sample.graph.nodes.filter((n) => n.name !== "ledger-sweeper") },
  "GET /api/graph/changes?since=2026-08-01T00:00:00Z&until=2026-12-01T00:00:00Z": sample.changes,
};
beforeEach(() => address.reset());

test("the start panel leads to the forgotten agent and its declared gaps", async () => {
  show(<Universe />, answers);
  await userEvent.click(await screen.findByRole("button", { name: /ledger-sweeper/ }));
  expect(await screen.findByText(/Not in the registry/)).toBeInTheDocument();
  expect(screen.getByText("nobody")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Trace its authority" })).toHaveAttribute("href", "/authority?identity=agent%3Aledger-sweeper");
});

test("search narrows the map and says so when nothing matches", async () => {
  show(<Universe />, answers);
  const machines = sample.graph.nodes.filter((n) => n.type !== "human");
  await screen.findByText(`map of ${machines.length} items, 0 new`);
  await userEvent.type(screen.getByRole("searchbox"), "zzz");
  expect(screen.getByText(/Nothing matches/)).toBeInTheDocument();
});

test("relationships can be filtered by kind", async () => {
  show(<Universe />, answers);
  const people = new Set(sample.graph.nodes.filter((n) => n.type === "human").map((n) => n.id));
  const drawn = sample.graph.edges.filter((e) => !people.has(e.source) && !people.has(e.target));
  await screen.findByText(`${drawn.length} lines`);
  await userEvent.click(screen.getByRole("checkbox", { name: "delegates to" }));
  expect(screen.getByText(`${drawn.filter((e) => e.kind !== "delegates_to").length} lines`)).toBeInTheDocument();
  expect(screen.getByText("Relationships (1 hidden)")).toBeInTheDocument();
});

test("hypothetical connections appear only when asked for", async () => {
  const asked = show(<Universe />, answers);
  const planned = await screen.findByRole("checkbox", { name: "planned" });
  expect(planned).not.toBeChecked();
  await userEvent.click(planned);
  await screen.findByText(/^map of/);
  expect(asked.mock.calls.map(([url]) => url)).toContain("/api/graph?planned=true");
});

test("changes since a date are listed and marked", async () => {
  const { fireEvent } = await import("@testing-library/react");
  show(<Universe />, answers);
  fireEvent.change(await screen.findByLabelText("Mark what is new since"), { target: { value: "2026-08-01" } });
  expect(await screen.findByText(/^Changes from 1 Aug 2026/)).toBeInTheDocument();
  expect(screen.getByText(new RegExp(`, ${sample.changes.new_nodes.length} new$`))).toBeInTheDocument();
});

test("an identity that did not exist yet on the chosen date is explained", async () => {
  const { fireEvent } = await import("@testing-library/react");
  address.set("/?identity=agent:ledger-sweeper");
  show(<Universe />, answers);
  fireEvent.change(await screen.findByLabelText("Show the company on"), { target: { value: "2026-08-01" } });
  expect(await screen.findByText(/is not known on this date/)).toBeInTheDocument();
});
