/** Decides where everything goes on the Trust Universe map. Plain functions, so they can be tested without a browser. */

import type { GraphEdge, GraphNode } from "./types";

/** Authority flows from left to right: from people, through agents and accounts, to what the business depends on. */
const LAYER: Record<string, number> = {
  human: 0, vendor: 0, ai_agent: 1, sub_agent: 2, unknown: 3, service_account: 3, cloud_workload: 4, application: 5,
  data_asset: 6, business_service: 7,
};
export const COLUMN = 260;
export const ROW = 40;
const TALLEST = 40;
const SWEEPS = 6;

export interface Place { x: number; y: number }

/** Puts each item in its layer, then repeatedly moves items next to what they connect to, so fewer lines cross. */
export function arrange(nodes: GraphNode[], edges: GraphEdge[]): Map<string, Place> {
  const layers = new Map<number, string[]>();
  for (const n of [...nodes].sort((a, b) => a.id.localeCompare(b.id))) {
    const layer = LAYER[n.type] ?? 3;
    layers.set(layer, [...(layers.get(layer) ?? []), n.id]);
  }
  const height = new Map<string, number>();
  const spread = (ids: string[]) => ids.forEach((id, i) => height.set(id, i - (ids.length - 1) / 2));
  layers.forEach(spread);
  const near = neighbours(edges);
  const columns = [...layers.entries()].sort(([a], [b]) => a - b).map(([, ids]) => ids);
  for (let i = 0; i < SWEEPS; i++) {
    for (const ids of i % 2 ? [...columns].reverse() : columns) {
      const pull = new Map(ids.map((id) => {
        const at = [...(near.get(id) ?? [])].map((n) => height.get(n)).filter((h) => h !== undefined);
        return [id, at.length ? at.reduce((sum, h) => sum + h, 0) / at.length : height.get(id)!];
      }));
      ids.sort((a, b) => pull.get(a)! - pull.get(b)! || a.localeCompare(b));
      spread(ids);
    }
  }
  const places = new Map<string, Place>();
  let x = 0;
  for (const ids of columns) {
    // A very tall layer is split into side-by-side columns; neighbours in the order stay on nearly the same height
    const parts = Math.ceil(ids.length / TALLEST);
    const rows = Math.ceil(ids.length / parts);
    ids.forEach((id, i) => places.set(id, {
      x: x + (i % parts) * COLUMN,
      y: (Math.floor(i / parts) - (rows - 1) / 2) * ROW + ((i % parts) * ROW) / parts,
    }));
    x += parts * COLUMN;
  }
  return places;
}

/** Where a line leaves and arrives, so that it never runs across the names of the two items it connects. */
export function sides(from: number, to: number): ["left" | "right", "left" | "right"] {
  if (to > from) return ["right", "left"];
  return to < from ? ["left", "right"] : ["left", "left"];
}

export function neighbours(edges: GraphEdge[]): Map<string, Set<string>> {
  const near = new Map<string, Set<string>>();
  const link = (a: string, b: string) => near.set(a, (near.get(a) ?? new Set()).add(b));
  for (const e of edges) {
    link(e.source, e.target);
    link(e.target, e.source);
  }
  return near;
}

/** Everything within this many steps, in either direction. */
export function around(id: string, edges: GraphEdge[], steps: number): Set<string> {
  const near = neighbours(edges);
  const found = new Set([id]);
  let edge = [id];
  for (let i = 0; i < steps; i++) {
    edge = edge.flatMap((e) => [...(near.get(e) ?? [])]).filter((n) => !found.has(n) && found.add(n));
  }
  return found;
}

export interface Filter { types: Set<string>; statuses: Set<string>; hiddenKinds?: Set<string>; search: string }

/** Search keeps the items that match and whatever they touch directly, so a match is never shown without its context. */
export function select(nodes: GraphNode[], edges: GraphEdge[], f: Filter): { nodes: GraphNode[]; edges: GraphEdge[] } {
  const allowed = new Set(nodes.filter((n) => f.types.has(n.type)).map((n) => n.id));
  let kept = edges.filter((e) => f.statuses.has(e.status) && !f.hiddenKinds?.has(e.kind) && allowed.has(e.source) && allowed.has(e.target));
  const wanted = f.search.trim().toLowerCase();
  if (wanted) {
    const hits = new Set([...allowed].filter((id) => id.toLowerCase().includes(wanted)));
    kept = kept.filter((e) => hits.has(e.source) || hits.has(e.target));
    const shown = new Set([...hits, ...kept.flatMap((e) => [e.source, e.target])]);
    return { nodes: nodes.filter((n) => shown.has(n.id)), edges: kept };
  }
  return { nodes: nodes.filter((n) => allowed.has(n.id)), edges: kept };
}

export const edgeKey = (e: GraphEdge) => `${e.kind}|${e.status}|${e.source}|${e.target}`;
