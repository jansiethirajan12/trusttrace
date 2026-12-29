"use client";

import Link from "next/link";
import { Id, Provenance } from "../basics";
import { Evidence } from "../evidence";
import { day, percent, words } from "@/lib/format";
import { edgeKey } from "@/lib/map";
import type { GraphChanges, GraphEdge, GraphNode, Status } from "@/lib/types";

const PEOPLE_AND_MACHINES = new Set(["human", "ai_agent", "sub_agent", "service_account", "cloud_workload", "unknown"]);

export function EdgeLine({ edge, from }: { edge: GraphEdge; from?: string }) {
  const outgoing = from === edge.source;
  return (
    <li className="border-line border-t py-2.5">
      <div className="mb-1 flex items-center justify-between gap-2">
        <span className="text-muted text-xs">{from && !outgoing ? "incoming, " : ""}{words(edge.kind)}</span>
        <Provenance status={edge.status as Status} />
      </div>
      {from ? <Id>{outgoing ? edge.target : edge.source}</Id> : <><Id>{edge.source}</Id> <span className="text-muted">to</span> <Id>{edge.target}</Id></>}
      <p className="text-muted mt-1 text-xs">
        {edge.detail}. {edge.classification === "hypothetical" ? `Hypothetical, planned for ${day(edge.since)}` : `${edge.classification === "inferred" ? "Not confirmed, f" : "Confirmed, f"}irst seen ${day(edge.since)}, last used ${edge.last_seen ? day(edge.last_seen) : "never in the logs"}`}, {percent(edge.confidence)} confidence.
      </p>
      <Evidence ids={edge.evidence} show={2} />
    </li>
  );
}

export function ItemDetails({ item, edges }: { item: GraphNode; edges: GraphEdge[] }) {
  const mine = edges.filter((e) => e.source === item.id || e.target === item.id);
  const query = `?identity=${encodeURIComponent(item.id)}`;
  return (
    <div>
      <p className="text-muted text-xs">{words(item.type)}{item.status === "active" ? "" : `, ${item.status}`}</p>
      <h2 className="heading mb-3"><Id>{item.id}</Id></h2>
      {!item.registered && <p className="text-inferred mb-3">Not in the registry. It is known only from the logs.</p>}
      <dl className="mb-4 grid grid-cols-[6rem_1fr] gap-y-1.5">
        {item.type !== "human" && <><dt className="text-muted">Owner</dt><dd>{item.owner ? <Id>{item.owner}</Id> : <span className="text-danger">nobody</span>}</dd></>}
        {item.data_class && <><dt className="text-muted">Data</dt><dd>{item.data_class}</dd></>}
        {item.drift > 0 && <><dt className="text-muted">Trust drift</dt><dd>{item.drift} of 100 (today)</dd></>}
      </dl>
      {PEOPLE_AND_MACHINES.has(item.type) && (
        <div className="mb-5 flex flex-wrap gap-2">
          <Link className="button" href={`/authority${query}`}>Trace its authority</Link>
          <Link className="button-quiet" href={`/investigations${query}`}>Its problems</Link>
          <Link className="button-quiet" href={`/rehearsal${query}`}>Rehearse a breach</Link>
        </div>
      )}
      <h3 className="mb-1 font-medium">Connections ({mine.length})</h3>
      <ul>{mine.map((e) => <EdgeLine key={edgeKey(e)} edge={e} from={item.id} />)}</ul>
    </div>
  );
}

export function ChangeList({ changes, onChoose }: { changes: GraphChanges; onChoose: (id: string) => void }) {
  const groups: [string, GraphEdge[]][] = [
    ["New connections", changes.new_edges], ["Gone", changes.gone_edges], ["Same connection, different permissions", changes.changed_edges]];
  const nothing = !changes.new_nodes.length && groups.every(([, g]) => !g.length);
  return (
    <div>
      <h2 className="heading mb-3">Changes from {day(changes.since)} to {day(changes.until)}</h2>
      {nothing && <p className="text-muted">Nothing changed between these dates.</p>}
      {changes.new_nodes.length > 0 && (
        <>
          <h3 className="mb-1 font-medium">New ({changes.new_nodes.length})</h3>
          <ul className="mb-4">{changes.new_nodes.map((id) => <li key={id}><button className="py-0.5 text-left hover:underline" onClick={() => onChoose(id)}><Id>{id}</Id></button></li>)}</ul>
        </>
      )}
      {groups.filter(([, g]) => g.length).map(([title, group]) => (
        <div key={title} className="mb-4">
          <h3 className="mb-1 font-medium">{title} ({group.length})</h3>
          <ul>{group.map((e) => <EdgeLine key={edgeKey(e)} edge={e} />)}</ul>
        </div>
      ))}
    </div>
  );
}
