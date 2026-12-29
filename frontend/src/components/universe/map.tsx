"use client";

import { Background, Controls, Handle, MarkerType, Position, ReactFlow, useReactFlow, type Edge, type Node, type NodeProps } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { memo, useEffect, useMemo } from "react";
import { COLOR, DASH } from "../basics";
import { arrange, edgeKey, sides } from "@/lib/map";
import type { GraphEdge, GraphNode, Status } from "@/lib/types";
import { words } from "@/lib/format";

interface ItemData extends Record<string, unknown> { item: GraphNode; isNew: boolean; faded: boolean; chosen: boolean; alert: boolean }
type Item = Node<ItemData, "item">;

const SIDES = [["left", Position.Left], ["right", Position.Right]] as const;

const TypeItem = memo(function TypeItem({ data }: NodeProps<Item>) {
  const { item, isNew, faded, chosen, alert } = data;
  return (
    <div style={{ width: 200 }}
      className={`bg-panel rounded border px-2 py-1 text-sm transition-opacity ${faded ? "opacity-20" : ""} ${chosen ? "border-text" : "border-line"} ${item.registered ? "" : "border-dashed !border-inferred"} ${isNew ? "ring-observed ring-2" : ""}`}>
      {SIDES.flatMap(([id, position]) => (["target", "source"] as const).map((type) => (
        <Handle key={type + id} id={id} type={type} position={position} isConnectable={false} className="!opacity-0" />
      )))}
      <div className="flex items-baseline gap-2">
        <span className="truncate font-mono">{item.name}</span>
        {alert && <span className="text-danger ml-auto" title="Trust drift is above the alert line">{Math.round(item.drift)}</span>}
      </div>
    </div>
  );
});
const nodeTypes = { item: TypeItem };

export interface MapProps {
  nodes: GraphNode[]; edges: GraphEdge[]; chosen: string | null; near: Set<string> | null;
  newNodes: Set<string>; newEdges: Set<string>; alertLine: number;
  onChoose: (id: string | null) => void; onEdge: (edge: GraphEdge) => void;
}

export function TrustMap(props: MapProps) {
  const { nodes, edges, chosen, near, newNodes, newEdges, alertLine, onChoose, onEdge } = props;
  const places = useMemo(() => arrange(nodes, edges), [nodes, edges]);
  const items = useMemo<Item[]>(() => nodes.map((n) => ({
    id: n.id, type: "item", position: places.get(n.id)!, ariaLabel: `${words(n.type)} ${n.name}`,
    data: { item: n, isNew: newNodes.has(n.id), faded: near !== null && !near.has(n.id), chosen: n.id === chosen, alert: n.drift >= alertLine },
  })), [nodes, places, newNodes, near, chosen, alertLine]);
  const lines = useMemo<Edge[]>(() => edges.map((e) => {
    const status = e.status as Status;
    const touching = chosen !== null && (e.source === chosen || e.target === chosen);
    const isNew = newEdges.has(edgeKey(e));
    const [from, to] = sides(places.get(e.source)!.x, places.get(e.target)!.x);
    return {
      id: edgeKey(e), source: e.source, target: e.target, sourceHandle: from, targetHandle: to, data: { edge: e }, zIndex: touching ? 1 : 0,
      ariaLabel: `${words(e.kind)}, ${status}: ${e.source} to ${e.target}`,
      markerEnd: { type: MarkerType.ArrowClosed, color: COLOR[status], width: 14, height: 14 },
      style: {
        stroke: COLOR[status], strokeDasharray: DASH[status], strokeWidth: touching || isNew ? 2.5 : 1.25,
        opacity: near !== null ? (touching ? 1 : near.has(e.source) && near.has(e.target) ? 0.45 : 0.06) : isNew || status !== "declared" ? 1 : 0.4,
      },
    };
  }), [edges, places, chosen, near, newEdges]);
  return (
    <ReactFlow className="[--xy-background-color:var(--color-page)]" nodes={items} edges={lines} nodeTypes={nodeTypes} forceColorMode="dark" fitView minZoom={0.15} maxZoom={2}
      nodesDraggable={false} nodesConnectable={false} deleteKeyCode={null} onlyRenderVisibleElements={false}
      onNodeClick={(_, n) => onChoose(n.id)} onEdgeClick={(_, e) => onEdge(e.data!.edge as GraphEdge)} onPaneClick={() => onChoose(null)}>
      <Background color="var(--color-line)" gap={28} />
      <Controls showInteractive={false} />
      <Refit when={nodes} />
    </ReactFlow>
  );
}

/** Brings everything into view again after a filter or date changed what is shown. */
function Refit({ when }: { when: unknown }) {
  const { fitView } = useReactFlow();
  useEffect(() => {
    const timer = setTimeout(() => void fitView({ padding: "4%", duration: 250, maxZoom: 1.1 }), 60);
    return () => clearTimeout(timer);
  }, [when, fitView]);
  return null;
}
