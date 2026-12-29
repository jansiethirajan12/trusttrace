import { expect, test } from "vitest";
import { arrange, sides, around, COLUMN, neighbours, ROW, select } from "@/lib/map";
import { graph } from "@/samples";

const everything = { types: new Set(graph.nodes.map((n) => n.type)), statuses: new Set(["declared", "observed", "inferred"]), search: "" };

test("every item has its own place and no two overlap", () => {
  const places = [...arrange(graph.nodes, graph.edges).values()];
  expect(places).toHaveLength(graph.nodes.length);
  for (const [i, a] of places.entries())
    for (const b of places.slice(i + 1)) expect(Math.abs(a.x - b.x) >= COLUMN || Math.abs(a.y - b.y) >= ROW - 0.01).toBe(true);
});

test("the same company always gives the same map, whatever order it arrives in", () => {
  const there = arrange(graph.nodes, graph.edges);
  const back = arrange([...graph.nodes].reverse(), graph.edges);
  for (const [id, place] of there) expect(back.get(id)).toEqual(place);
});

test("ordering by connections makes lines shorter than alphabetical order", () => {
  const places = arrange(graph.nodes, graph.edges);
  const alphabetical = arrange(graph.nodes, []);
  const length = (p: typeof places) => graph.edges.reduce((sum, e) => sum + Math.abs(p.get(e.source)!.y - p.get(e.target)!.y), 0);
  expect(length(places)).toBeLessThan(length(alphabetical));
});

test("the neighbourhood grows step by step", () => {
  const id = "agent:ledger-sweeper";
  expect(around(id, graph.edges, 0)).toEqual(new Set([id]));
  expect(around(id, graph.edges, 1)).toEqual(new Set([id, ...neighbours(graph.edges).get(id)!]));
  expect(around(id, graph.edges, 2).size).toBeGreaterThan(around(id, graph.edges, 1).size);
});

test("filters never leave a line without both of its ends", () => {
  for (const f of [everything, { ...everything, search: "LEDGER" }, { ...everything, types: new Set(["ai_agent", "application"]) },
    { ...everything, statuses: new Set(["inferred"]) }]) {
    const { nodes, edges } = select(graph.nodes, graph.edges, f);
    const ids = new Set(nodes.map((n) => n.id));
    expect(nodes.length).toBeGreaterThan(0);
    expect(edges.every((e) => ids.has(e.source) && ids.has(e.target) && f.statuses.has(e.status))).toBe(true);
  }
});

test("P1-031 a line leaves on the side where the other item is, so it never crosses out a name", () => {
  expect(sides(0, 260)).toEqual(["right", "left"]);
  expect(sides(260, 0)).toEqual(["left", "right"]);
  expect(sides(260, 260)).toEqual(["left", "left"]);
});
