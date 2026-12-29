"use client";

import { useState } from "react";
import { Figure, Id, Problem, Section } from "../basics";
import { percent } from "@/lib/format";
import type { Attack, Containment, Fix, Outcome } from "@/lib/types";
import { useAction } from "@/lib/use-api";
import { Record } from "./record";

const LIMIT = 5;
const keyOf = (o: Outcome) => o.action;

/** Compares fixes on a copy. There is deliberately no button that applies one. */
export function Contain({ attack }: { attack: Attack }) {
  const search = useAction<Containment>();
  const found = search.data;
  return (
    <>
      <Section title="How to contain it" status="simulated">
        {!found && (
          <button type="button" className="button" disabled={search.busy} onClick={() => search.run("/simulations/containment", attack)}>
            {search.busy ? "Trying every fix on a copy…" : "Find the smallest safe fix"}
          </button>
        )}
        {search.error && <Problem>{search.error}</Problem>}
        {found && (found.recommendation
          ? <><p className="text-muted mb-1">Recommended</p><Result outcome={found.recommendation} /></>
          : <p>No single fix or combination removes enough exposure without a person weighing the cost. Compare the options below.</p>)}
      </Section>
      {found && <Options attack={attack} options={found.options} />}
      {found && (attack.credential || attack.without_rules
        ? <Section title="Keep the proof"><p>Only a rehearsal with full control and every rule can be recorded, so that recorded findings can be compared.</p></Section>
        : <Record id={attack.identity} />)}
    </>
  );
}

export function Result({ outcome: o }: { outcome: Omit<Outcome, "fixes"> }) {
  return (
    <div>
      <p className="mb-4 text-base font-medium">{o.action}</p>
      <div className="mb-4 flex flex-wrap gap-10">
        <Figure value={`${o.exposure_before} → ${o.exposure_after}`} label={`exposure, ${percent(o.reduction)} removed`} />
        <Figure value={`${o.paths_before} → ${o.paths_after}`} label={`routes without approval${o.counts_are_minimum ? ", at least" : ""}`} />
        <Figure value={o.work_broken.length} label="pieces of legitimate work that would stop" alarming={o.work_broken.length > 0} />
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Names title="No longer reachable" ids={o.now_safe} />
        <Names title="Still reachable" ids={o.still_exposed} />
        {o.work_broken.length > 0 && <Names title="Work that would stop" ids={o.work_broken} plain />}
        {o.services_disrupted.length > 0 && <Names title="Business services that would lose documented work" ids={o.services_disrupted} />}
        {o.work_slowed.length > 0 && <Names title="Work that would wait for approval" ids={o.work_slowed} plain />}
      </div>
      {o.breaks_nothing_known && <p className="mt-4">It breaks no work that is documented or visible in the logs.</p>}
      {o.note && <p className="text-muted mt-2">{o.note}</p>}
    </div>
  );
}

function Names({ title, ids, plain }: { title: string; ids: string[]; plain?: boolean }) {
  return (
    <div>
      <h3 className="text-muted mb-1 text-xs">{title}</h3>
      {ids.length ? <ul>{ids.map((i) => <li key={i}>{plain ? i : <Id>{i}</Id>}</li>)}</ul> : <p>nothing</p>}
    </div>
  );
}

function Options({ attack, options }: { attack: Attack; options: Outcome[] }) {
  const [chosen, setChosen] = useState<string[]>([]);
  const [safeOnly, setSafeOnly] = useState(true);
  const trial = useAction<Outcome>();
  const helpful = options.filter((o) => o.reduction > 0);
  const rows = safeOnly ? helpful.filter((o) => o.breaks_nothing_known || chosen.includes(keyOf(o))) : options;
  const fixes: Fix[] = options.filter((o) => chosen.includes(keyOf(o))).flatMap((o) => o.fixes);
  const flip = (key: string) => setChosen((c) => (c.includes(key) ? c.filter((k) => k !== key) : [...c, key]));
  return (
    <Section title="Compare and combine fixes" status="simulated"
      aside={<label className="flex items-center gap-2"><input type="checkbox" checked={safeOnly} onChange={(e) => setSafeOnly(e.target.checked)} />Only fixes that help and break nothing</label>}>
      <div className="max-h-96 overflow-auto">
        <table className="w-full">
          <thead className="table-head bg-page sticky top-0"><tr><th><span className="sr-only">Choose</span></th><th>Fix</th><th className="text-right">Exposure left</th><th>Services hit</th><th className="text-right">Work stopped</th><th className="text-right">Work slowed</th></tr></thead>
          <tbody>
            {rows.map((o) => {
              const picked = chosen.includes(keyOf(o));
              return (
                <tr key={keyOf(o)} className="border-line border-b">
                  <td className="py-2 pr-3"><input type="checkbox" aria-label={o.action} checked={picked} disabled={!picked && chosen.length >= LIMIT} onChange={() => flip(keyOf(o))} /></td>
                  <td className="pr-4">{o.action}</td>
                  <td className="pr-4 text-right tabular-nums">{o.exposure_after}</td>
                  <td className="pr-4">{o.services_disrupted.map((s) => <div key={s}><Id>{s}</Id></div>)}</td>
                  <td className={`pr-4 text-right tabular-nums ${o.work_broken.length ? "text-danger" : ""}`}>{o.work_broken.length}</td>
                  <td className="text-right tabular-nums">{o.work_slowed.length}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!rows.length && <p className="text-muted py-3">Every fix that helps would also stop or slow some work. Untick the box to weigh them yourself.</p>}
      </div>
      <button type="button" className="button mt-4" disabled={!fixes.length || trial.busy} onClick={() => trial.run("/simulations/fixes", { ...attack, fixes })}>
        {trial.busy ? "Trying…" : `Try ${chosen.length || "the chosen"} together on a copy`}
      </button>
      <span className="text-muted ml-3 text-xs">Up to {LIMIT} at once</span>
      {trial.error && <Problem>{trial.error}</Problem>}
      {trial.data && <div className="border-simulated mt-5 border-l-2 pl-4"><Result outcome={trial.data} /></div>}
    </Section>
  );
}
