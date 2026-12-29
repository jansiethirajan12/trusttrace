"use client";

import Link from "next/link";
import { useState } from "react";
import { Id, Section, Wait } from "./basics";
import { EdgeLine } from "./universe/details";
import { count, day, words } from "@/lib/format";
import { edgeKey } from "@/lib/map";
import type { IdentityChange, Overview, Power, Snapshot, SnapshotComparison } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export function SnapshotScreen() {
  const stored = useApi<Snapshot[]>("/snapshots");
  return (
    <div className="max-w-5xl p-6">
      <header className="mb-6">
        <h1 className="text-xl font-semibold">Snapshot Comparison</h1>
        <p className="text-muted">What did the records say then, what do they say now, and who gained power in between?</p>
      </header>
      <Wait on={stored}>{(all) => (all.length > 1 ? <Choice all={all} /> : <OnlyOne />)}</Wait>
    </div>
  );
}

function OnlyOne() {
  return (
    <div className="max-w-2xl space-y-3">
      <p>Only one state of the company is stored, so there is nothing to compare it with.</p>
      <p>To store how the records looked on an earlier day, run this in the backend folder:</p>
      <pre className="bg-panel border-line overflow-x-auto rounded border p-3 font-mono text-xs">python -m trusttrace.manage seed --as-of 2026-09-01</pre>
    </div>
  );
}

/** The list arrives with the latest state first, so "earlier than the chosen one" is everything after it. */
function Choice({ all }: { all: Snapshot[] }) {
  const [after, setAfter] = useState(all[0]!.label);
  const chosen = all.find((s) => s.label === after)!;
  const earlier = all.filter((s) => s.as_of < chosen.as_of);
  const [wanted, setBefore] = useState("");
  const before = earlier.find((s) => s.label === wanted) ?? earlier[0];
  const result = useApi<SnapshotComparison>(
    before ? `/snapshots/compare?before=${encodeURIComponent(before.label)}&after=${encodeURIComponent(after)}` : null);
  const name = (s: Snapshot) => `${day(s.as_of)}: ${s.label}${s.current ? " (current)" : ""}`;
  return (
    <>
      <div className="mb-6 flex flex-wrap gap-5">
        <label className="min-w-0"><span className="label">Earlier state</span>
          <select className="field" value={before?.label ?? ""} disabled={!before} onChange={(e) => setBefore(e.target.value)}>
            {earlier.map((s) => <option key={s.label} value={s.label}>{name(s)}</option>)}
          </select></label>
        <label className="min-w-0"><span className="label">Later state</span>
          <select className="field" value={after} onChange={(e) => setAfter(e.target.value)}>
            {all.map((s) => <option key={s.label} value={s.label}>{name(s)}</option>)}
          </select></label>
      </div>
      {before ? <Wait on={result}>{(c) => <Result c={c} />}</Wait> : <p>No earlier state is stored. Choose another later state.</p>}
    </>
  );
}

const TOTALS: [Exclude<keyof Overview, "detections">, string][] = [
  ["identities", "Identities"], ["unregistered", "Not in the registry"], ["hidden_links", "Connections nobody declared"],
  ["drift_alerts", "Identities over the drift alert line"], ["trust_debt", "Trust debt points"]];

function Result({ c }: { c: SnapshotComparison }) {
  const moved = (i: IdentityChange) => [i.gained, i.lost, i.no_longer_approved, i.now_approved].some((x) => x.length);
  const power = c.identities.filter(moved), others = c.identities.filter((i) => !moved(i));
  const named = (ids: string[]) => <ul className="mb-4">{ids.map((id) => <li key={id}><Id>{id}</Id></li>)}</ul>;
  const nothing = !c.identities.length && ![c.new_nodes, c.gone_nodes, c.changed_nodes, c.new_edges, c.gone_edges, c.changed_edges].some((x) => x.length);
  if (nothing) return <p>The two states are the same.</p>;
  return (
    <>
      <Section title="The company as a whole">
        <table className="w-full max-w-2xl">
          <thead className="table-head"><tr><th><span className="sr-only">Measure</span></th><th className="text-right">{day(c.before.as_of)}</th><th className="text-right">{day(c.after.as_of)}</th></tr></thead>
          <tbody>{TOTALS.map(([key, label]) => (
            <tr key={key} className="border-line border-b"><td className="py-1.5">{label}</td>
              <td className="text-muted pr-4 text-right tabular-nums">{c.before[key]}</td><td className="pr-4 text-right tabular-nums">{c.after[key]}</td></tr>
          ))}</tbody>
        </table>
      </Section>
      {power.length > 0 && (
        <Section title={`Who gained or lost power or approval (${power.length})`}>
          <ul>{power.map((i) => <PowerRow key={i.identity} change={i} />)}</ul>
          <p className="text-muted mt-3 text-xs">Sorted by power that is new or newly without approval. This counts everything an identity can use, also through others.</p>
        </Section>
      )}
      {(c.new_nodes.length > 0 || c.new_edges.length > 0) && (
        <Section title="What appeared">{named(c.new_nodes)}<ul>{c.new_edges.map((e) => <EdgeLine key={edgeKey(e)} edge={e} />)}</ul></Section>
      )}
      {(c.gone_nodes.length > 0 || c.gone_edges.length > 0) && (
        <Section title="What disappeared">{named(c.gone_nodes)}<ul>{c.gone_edges.map((e) => <EdgeLine key={edgeKey(e)} edge={e} />)}</ul></Section>
      )}
      {(c.changed_nodes.length > 0 || c.changed_edges.length > 0) && (
        <Section title="What was changed">
          <ul className="space-y-2">
            {c.changed_nodes.map((n) => <li key={n.id + n.field}><Id>{n.id}</Id> <span className="text-muted">{words(n.field)}:</span> {n.before ?? "none"} → {n.after ?? "none"}</li>)}
            {c.changed_edges.map((e) => <li key={e.source + e.target + e.kind}><Id>{e.source}</Id> <span className="text-muted">{words(e.kind)}</span> <Id>{e.target}</Id><span className="text-muted">:</span> {e.before} → {e.after}</li>)}
          </ul>
        </Section>
      )}
      {others.length > 0 && (
        <Section title="Same power, different risk">
          <details>
            <summary className="cursor-pointer">{count(others.length, "identity", "identities")} with a different drift or trust debt</summary>
            <ul className="mt-3 space-y-1.5">{others.map((i) => <li key={i.identity}><Id>{i.identity}</Id> <Moved change={i} /></li>)}</ul>
          </details>
        </Section>
      )}
    </>
  );
}

function Moved({ change: c }: { change: IdentityChange }) {
  return <span className="text-muted text-xs">drift {c.drift_before} → {c.drift_after}, trust debt {c.debt_before} → {c.debt_after}</span>;
}

function PowerRow({ change }: { change: IdentityChange }) {
  const list = (title: string, items: Power[], sign: string) => items.map((p) => (
    <li key={title + p.permission}>
      <span aria-hidden="true">{sign}</span>{"+−".includes(sign) && <span className="sr-only">{title}</span>} <Id>{p.permission}</Id>{" "}
      {sign === "!" && <span className="text-danger text-xs">still held, no longer approved</span>}
      {sign === "=" && <span className="text-muted text-xs">still held, now approved</span>}
      {sign === "+" && <span className={p.approved ? "text-muted text-xs" : "text-danger text-xs"}>{p.approved ? "approved" : "not approved"}</span>}
    </li>
  ));
  return (
    <li className="border-line border-t py-3 first:border-t-0">
      <p className="mb-1"><Link className="hover:underline" href={`/authority?identity=${encodeURIComponent(change.identity)}`}><Id>{change.identity}</Id></Link> <Moved change={change} /></p>
      <ul className="pl-4">{list("gained", change.gained, "+")}{list("lost", change.lost, "−")}{list("still held, no longer approved", change.no_longer_approved, "!")}{list("still held, now approved", change.now_approved, "=")}</ul>
    </li>
  );
}
