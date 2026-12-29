"use client";

import { ViewerNote, useMayAct } from "../account";
import { Assumptions, COLOR, DASH, Figure, Id, Problem, Section } from "../basics";
import { Chain } from "../chain";
import { Investigation } from "../investigation";
import { Contain } from "./contain";
import { useState } from "react";
import { count, words } from "@/lib/format";
import type { AttackPath, Rehearsal } from "@/lib/types";
import { useAction } from "@/lib/use-api";

export function RehearsalScreen() {
  return (
    <Investigation title="Breach Rehearsal" question="If an attacker took over this identity, what could they reach, and what is the smallest safe way to stop it?">
      {(id) => <Rehearse id={id} />}
    </Investigation>
  );
}

function Rehearse({ id }: { id: string }) {
  const rehearsal = useAction<Rehearsal>();
  const mayAct = useMayAct();
  const r = rehearsal.data;
  return (
    <>
      <Section title={id}>
        <p className="mb-4 max-w-2xl">The rehearsal runs on a copy of the company. Nothing real is touched, and nothing is changed.</p>
        <button type="button" className="button" disabled={!mayAct || rehearsal.busy} onClick={() => rehearsal.run("/simulations/rehearse", { identity: id })}>
          {rehearsal.busy ? "Rehearsing…" : r ? "Rehearse again" : "Rehearse a breach"}
        </button>
        <ViewerNote />
        {rehearsal.error && <Problem>{rehearsal.error}</Problem>}
      </Section>
      {r && (
        <>
          <Reach r={r} />
          {r.paths.length > 0 && <><Paths r={r} /><Contain id={id} /></>}
        </>
      )}
    </>
  );
}

function Reach({ r }: { r: Rehearsal }) {
  const targets = Object.entries(r.targets).sort(([, a], [, b]) => b! - a!);
  return (
    <Section title="What could be reached" status="simulated">
      <div className="mb-5 flex flex-wrap gap-10">
        <Figure value={r.exposure} label="exposure: the value of everything reachable" alarming={r.exposure > 0} />
        <Figure value={`${r.path_count}${r.path_count_is_minimum ? "+" : ""}`} label={r.path_count === 1 ? "route" : "routes"} />
        <Figure value={r.identities.length} label="further identities taken over on the way" />
      </div>
      {targets.length ? (
        <table>
          <thead className="table-head"><tr><th>Sensitive data and critical services</th><th className="text-right">Value</th></tr></thead>
          <tbody>{targets.map(([id, value]) => <tr key={id} className="border-line border-b"><td className="py-1.5 pr-10"><Id>{id}</Id></td><td className="text-right tabular-nums">{value}</td></tr>)}</tbody>
        </table>
      ) : <p>No sensitive data and no critical service can be reached from here.</p>}
      <p className="text-muted mt-4">
        {r.direct.length ? <>Reached directly: {r.direct.map((d) => <span key={d} className="mr-3"><Id>{d}</Id></span>)}</> : "Nothing is reached directly."}
        {r.identities.length > 0 && <><br />Taken over on the way: {r.identities.map((d) => <span key={d} className="mr-3"><Id>{d}</Id></span>)}</>}
      </p>
      <p className="mt-4 max-w-2xl">{r.warning}</p>
      <Assumptions items={r.assumptions} />
    </Section>
  );
}

function Paths({ r }: { r: Rehearsal }) {
  const kinds = Object.keys(r.notable_paths);
  const [chosen, setChosen] = useState(kinds.find((k) => r.notable_paths[k]) ?? "all");
  const one = r.notable_paths[chosen];
  const paths = chosen === "all" ? r.paths : one ? [one] : [];
  const used = [...new Set(paths.flatMap((p) => p.rules))];
  return (
    <Section title="Routes an attacker might compare" status="simulated">
      <div className="mb-5 flex flex-wrap gap-2" role="group" aria-label="Which route">
        {[...kinds, "all"].map((k) => {
          const missing = k !== "all" && !r.notable_paths[k];
          return (
            <button key={k} type="button" disabled={missing} aria-pressed={k === chosen} onClick={() => setChosen(k)}
              title={missing ? "No route of this kind exists" : undefined}
              className="button-quiet aria-pressed:border-text aria-pressed:bg-raised">
              {k === "all" ? `all ${r.paths.length}` : k}
            </button>
          );
        })}
      </div>
      <ul className="space-y-5">{paths.map((p, i) => <li key={i}><Route path={p} /></li>)}</ul>
      {chosen === "all" && r.path_count > r.paths.length && <p className="text-muted mt-3">Showing the first {r.paths.length} of {count(r.path_count, "route")}.</p>}
      <dl className="text-muted mt-5 space-y-1 text-xs">
        {used.map((rule) => <div key={rule}><dt className="text-text inline">{words(rule)}: </dt><dd className="inline">{r.rules[rule]}</dd></div>)}
      </dl>
    </Section>
  );
}

function Route({ path }: { path: AttackPath }) {
  const { links, joins } = steps(path);
  return (
    <>
      <Chain links={links} joins={joins} color={COLOR.simulated} dash={DASH.simulated} />
      {path.needs_approval && <p className="text-muted mt-1 text-xs">A person would have to approve a step on this route.</p>}
    </>
  );
}

/** A path moves between states such as "app:payments-core|admin". The part after the bar says what is held there. */
export function steps(path: AttackPath) {
  const held = path.states.map((s) => s.split("|") as [string, string]);
  return {
    links: held.map(([id, position]) => ({ id, note: position === "control" ? "under the attacker's control" : words(position ?? "") })),
    joins: path.rules.map(words),
  };
}
