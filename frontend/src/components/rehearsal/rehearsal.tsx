"use client";

import { ViewerNote, useMayAct } from "../account";
import { Assumptions, COLOR, DASH, Figure, Id, Problem, Section } from "../basics";
import { Chain } from "../chain";
import { Investigation } from "../investigation";
import { Assume } from "./assume";
import { Contain } from "./contain";
import { useState } from "react";
import { count, percent, words } from "@/lib/format";
import type { Attack, AttackPath, Rehearsal } from "@/lib/types";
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
  const [attack, setAttack] = useState<Attack>({ identity: id });
  const [tried, setTried] = useState<Attack>(attack); // what the result on the screen was calculated with
  const start = () => { setTried(attack); void rehearsal.run("/simulations/rehearse", attack); };
  return (
    <>
      <Section title={id}>
        <p className="mb-4 max-w-2xl">The rehearsal runs on a copy of the company. Nothing real is touched, and nothing is changed.</p>
        <Assume id={id} attack={attack} onChange={setAttack} />
        <button type="button" className="button" disabled={!mayAct || rehearsal.busy} onClick={start}>
          {rehearsal.busy ? "Rehearsing…" : r ? "Rehearse again" : "Rehearse a breach"}
        </button>
        <ViewerNote />
        {r && attack !== tried && <p role="status" className="text-muted mt-3">The result below still shows the earlier assumptions. Rehearse again to update it.</p>}
        {rehearsal.error && <Problem>{rehearsal.error}</Problem>}
      </Section>
      {r && (
        <>
          <Reach r={r} />
          {r.paths.length > 0 && <><Paths r={r} /><Points r={r} /><Contain key={JSON.stringify(tried)} attack={tried} /></>}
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
      {r.downstream.length > 0 && (
        <p className="text-muted mt-3">
          Depends on something the attacker could change: {r.downstream.map((d) => <span key={d.id} className="mr-3"><Id>{d.id}</Id>{d.steps > 1 && ` (${d.steps} steps away)`}</span>)}
        </p>
      )}
      {(r.credential || r.without_rules.length > 0) && (
        <p className="mt-4">Assumed: {r.credential ? <>only <Id>{r.credential}</Id> was stolen</> : "the whole identity was taken over"}
          {r.without_rules.length > 0 && `, and the attacker cannot use: ${r.without_rules.map(words).join(", ")}`}.</p>
      )}
      <p className="mt-4 max-w-2xl">{r.warning}</p>
      <Assumptions items={r.assumptions} />
    </Section>
  );
}

/** "app:payments-core|admin" -> the system, and what is held there. Only the last bar counts: names come from logs. */
function place(state: string): [string, string] {
  const bar = state.lastIndexOf("|");
  return [state.slice(0, bar), decodeURIComponent(state.slice(bar + 1))];
}

function State({ of }: { of: string }) {
  const [id, position] = place(of);
  return <><Id>{id}</Id> <span className="text-muted">{position === "control" ? "under control" : words(position)}</span></>;
}

function Points({ r }: { r: Rehearsal }) {
  return (
    <Section title="Where every route must pass" status="simulated">
      {r.containment_points.length ? (
        <>
          <p className="mb-3 max-w-2xl">Close one of these positions and everything behind it is out of reach, whichever route is taken.</p>
          <table>
            <thead className="table-head"><tr><th>Position</th><th>Protects</th><th className="text-right">Share of the exposure</th></tr></thead>
            <tbody>
              {r.containment_points.map((p) => (
                <tr key={p.state} className="border-line border-b align-baseline">
                  <td className="py-1.5 pr-8"><State of={p.state} /></td>
                  <td className="pr-8">{p.protects.map((t) => <div key={t}><Id>{t}</Id></div>)}</td>
                  <td className="text-right tabular-nums">{percent(p.share)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : <p>There is no single such position: each target is reached directly, or on several separate routes.</p>}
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
      <p className="text-muted mt-3 text-xs">Routes of more than {r.path_step_limit} steps are not listed. What can be reached is exact all the same.</p>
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
  const held = path.states.map(place);
  return {
    links: held.map(([id, position]) => ({ id, note: position === "control" ? "under the attacker's control" : words(position ?? "") })),
    joins: path.rules.map(words),
  };
}
