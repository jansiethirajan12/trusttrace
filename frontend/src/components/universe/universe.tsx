"use client";

import { useMemo, useState } from "react";
import { Problem, Provenance, Wait } from "../basics";
import { useIdentity } from "../use-identity";
import { ChangeList, EdgeLine, ItemDetails } from "./details";
import { TrustMap } from "./map";
import { count, words } from "@/lib/format";
import { around, edgeKey, select } from "@/lib/map";
import type { GraphChanges, GraphEdge, Overview, Status, TrustGraph } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const STATUSES: Status[] = ["declared", "observed", "inferred", "planned"];
const NOTHING = new Set<string>();
const PEOPLE = new Set(["human"]); // hidden at first: 40 people with a handful of permissions each would bury the rest
const PLANS = new Set(["planned"]); // hypothetical connections appear only when somebody asks for them
/** The end of the chosen day, but never later than the day the company's records stop. */
const until = (date: string, last: string) => (date >= last.slice(0, 10) ? last : `${date}T23:59:59Z`);

export function Universe() {
  const overview = useApi<Overview>("/overview");
  return <Wait on={overview}>{(o) => <Explorer overview={o} />}</Wait>;
}

function Explorer({ overview }: { overview: Overview }) {
  const [chosen, choose] = useIdentity();
  const [edge, setEdge] = useState<GraphEdge>();
  const [search, setSearch] = useState("");
  const [hiddenTypes, setHiddenTypes] = useState(PEOPLE);
  const [hiddenStatuses, setHiddenStatuses] = useState(PLANS);
  const [hiddenKinds, setHiddenKinds] = useState(NOTHING);
  const [onlyNear, setOnlyNear] = useState(false);
  const [at, setAt] = useState("");
  const [since, setSince] = useState("");
  const last = overview.as_of;

  const asked = [at && `at=${encodeURIComponent(until(at, last))}`, !hiddenStatuses.has("planned") && "planned=true"].filter(Boolean).join("&");
  const graph = useApi<TrustGraph>(asked ? `/graph?${asked}` : "/graph");
  const changes = useApi<GraphChanges>(
    since ? `/graph/changes?since=${encodeURIComponent(`${since}T00:00:00Z`)}&until=${encodeURIComponent(at ? until(at, last) : last)}` : null);

  const shown = useMemo(() => {
    if (!graph.data) return undefined;
    const types = new Set(graph.data.nodes.map((n) => n.type).filter((t) => !hiddenTypes.has(t)));
    const kept = select(graph.data.nodes, graph.data.edges, { types, statuses: new Set(STATUSES.filter((s) => !hiddenStatuses.has(s))), hiddenKinds, search });
    if (!onlyNear || !chosen) return kept;
    const near = around(chosen, kept.edges, 2);
    return { nodes: kept.nodes.filter((n) => near.has(n.id)), edges: kept.edges.filter((e) => near.has(e.source) && near.has(e.target)) };
  }, [graph.data, hiddenTypes, hiddenStatuses, hiddenKinds, search, onlyNear, chosen]);
  const near = useMemo(() => (shown && chosen ? around(chosen, shown.edges, 1) : null), [shown, chosen]);
  const newNodes = useMemo(() => new Set(changes.data?.new_nodes), [changes.data]);
  const newEdges = useMemo(() => new Set(changes.data?.new_edges.map(edgeKey)), [changes.data]);

  const item = graph.data?.nodes.find((n) => n.id === chosen);
  const pick = (id: string | null) => { setEdge(undefined); choose(id); };
  const flip = (set: Set<string>, value: string) => {
    const next = new Set(set);
    if (!next.delete(value)) next.add(value);
    return next;
  };

  return (
    <div className="flex h-full flex-col">
      <h1 className="sr-only">Trust Universe</h1>
      <div className="border-line flex flex-wrap items-end gap-x-5 gap-y-3 border-b px-4 py-3">
        <label className="w-56"><span className="label">Find an identity, app or service</span>
          <input type="search" className="field" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="ledger" /></label>
        <label><span className="label">Show the company on</span>
          <input type="date" className="field" value={at} min={overview.records_begin.slice(0, 10)} max={last.slice(0, 10)} onChange={(e) => setAt(e.target.value)} /></label>
        <label><span className="label">Mark what is new since</span>
          <input type="date" className="field" value={since} min={overview.records_begin.slice(0, 10)} max={at || last.slice(0, 10)} onChange={(e) => setSince(e.target.value)} /></label>
        <fieldset className="flex gap-4 pb-2">
          <legend className="sr-only">Show connections that are</legend>
          {STATUSES.map((s) => (
            <label key={s} className="flex items-center gap-1.5">
              <input type="checkbox" checked={!hiddenStatuses.has(s)} onChange={() => setHiddenStatuses(flip(hiddenStatuses, s))} /><Provenance status={s} />
            </label>
          ))}
        </fieldset>
        <Choose title="Items" all={graph.data?.nodes.map((n) => n.type)} hidden={hiddenTypes} onFlip={(t) => setHiddenTypes(flip(hiddenTypes, t))} />
        <Choose title="Relationships" all={graph.data?.edges.map((e) => e.kind)} hidden={hiddenKinds} onFlip={(k) => setHiddenKinds(flip(hiddenKinds, k))} />
        <label className={`flex items-center gap-2 pb-2 ${chosen ? "" : "text-muted"}`}>
          <input type="checkbox" checked={onlyNear} disabled={!chosen} onChange={(e) => setOnlyNear(e.target.checked)} />Only around the selection
        </label>
      </div>
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <div className="relative min-h-80 min-w-0 flex-1">
          <Wait on={graph}>{() => shown!.nodes.length === 0 ? <p className="text-muted p-6">Nothing matches. Clear the search or show more kinds.</p> : (
            <TrustMap nodes={shown!.nodes} edges={shown!.edges} chosen={chosen} near={near} newNodes={newNodes} newEdges={newEdges}
              alertLine={overview.alert_line} onChoose={pick} onEdge={setEdge} />
          )}</Wait>
        </div>
        <aside aria-label="Details" className="border-line max-h-[45vh] w-full overflow-y-auto border-t p-4 lg:max-h-none lg:w-80 lg:border-t-0 lg:border-l">
          {changes.error && <Problem>{changes.error}</Problem>}
          {edge ? <><h2 className="heading mb-2">Connection</h2><ul><EdgeLine edge={edge} /></ul></>
            : item ? <ItemDetails item={item} edges={graph.data!.edges} />
            : chosen && graph.data ? <p className="text-muted">{chosen} is not known on this date.</p>
            : changes.data ? <ChangeList changes={changes.data} onChoose={pick} />
            : <Start overview={overview} graph={graph.data} onChoose={pick} />}
        </aside>
      </div>
    </div>
  );
}

/** Which kinds to show. Only the kinds that the company really has are offered. */
function Choose({ title, all, hidden, onFlip }: { title: string; all?: string[]; hidden: Set<string>; onFlip: (kind: string) => void }) {
  const kinds = [...new Set(all)].sort();
  const off = kinds.filter((k) => hidden.has(k)).length;
  return (
    <details className="relative pb-1.5">
      <summary className="cursor-pointer">{title}{off ? ` (${off} hidden)` : ""}</summary>
      <div className="bg-raised border-line absolute top-full left-0 z-10 w-52 space-y-1.5 rounded border p-3">
        {kinds.map((k) => (
          <label key={k} className="flex items-center gap-2"><input type="checkbox" checked={!hidden.has(k)} onChange={() => onFlip(k)} />{words(k)}</label>
        ))}
      </div>
    </details>
  );
}

function Start({ overview, graph, onChoose }: { overview: Overview; graph?: TrustGraph; onChoose: (id: string) => void }) {
  const drifting = graph?.nodes.filter((n) => n.drift >= overview.alert_line).sort((a, b) => b.drift - a.drift) ?? [];
  return (
    <div>
      <h2 className="heading mb-2">Where to start</h2>
      <p className="text-muted mb-4">
        {count(overview.identities, "identity", "identities")}, {overview.unregistered} of them not in the registry.
        The logs reveal {count(overview.hidden_links, "connection")} that nobody declared.
      </p>
      <h3 className="mb-1 font-medium">Furthest from what was approved</h3>
      <ul>
        {drifting.map((n) => (
          <li key={n.id}>
            <button className="hover:bg-raised -mx-2 flex w-[calc(100%+1rem)] justify-between gap-3 rounded px-2 py-1.5 text-left" onClick={() => onChoose(n.id)}>
              <span className="truncate font-mono">{n.name}</span><span className="text-danger tabular-nums">{n.drift}</span>
            </button>
          </li>
        ))}
      </ul>
      <p className="text-muted mt-4 text-xs">Red numbers are today&apos;s trust drift, from 0 to 100. Dashed boxes are not in the registry.</p>
    </div>
  );
}
