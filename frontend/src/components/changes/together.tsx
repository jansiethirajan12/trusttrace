"use client";

import { useState } from "react";
import { ViewerNote, useMayAct } from "../account";
import { Assumptions, COLOR, DASH, Figure, Id, Problem, Section } from "../basics";
import { Chain } from "../chain";
import { Gates, Verdict } from "./assessment-view";
import type { ProjectRow, TogetherAnswer } from "@/lib/types";
import { useAction } from "@/lib/use-api";

const KINDS: Record<string, string> = { "new-reach": "could newly reach", unapproved: "would hold without approval", stops: "would lose", impossible: "could not do" };

/** Each project is judged alone. This asks what happens when several of them go live. */
export function Together({ projects }: { projects: ProjectRow[] }) {
  const [left, setLeft] = useState<string[]>([]);
  const ask = useAction<TogetherAnswer>(), mayAct = useMayAct();
  const chosen = projects.filter((p) => !left.includes(p.id)).map((p) => p.id);
  const asked = ask.data?.projects.map((p) => p.id).join() === chosen.join();
  return (
    <>
      <Section title="Which projects go live?">
        <ul className="mb-4 space-y-1.5">
          {projects.map((p) => (
            <li key={p.id}><label className="inline-flex items-baseline gap-2">
              <input type="checkbox" checked={!left.includes(p.id)} onChange={(e) => setLeft(e.target.checked ? left.filter((x) => x !== p.id) : [...left, p.id])} />
              <span>{p.name} <span className="text-xs"><span className="text-muted">alone:</span> <Verdict verdict={p.verdict} /></span></span>
            </label></li>
          ))}
        </ul>
        <button type="button" className="button" disabled={!mayAct || ask.busy || chosen.length < 2} onClick={() => ask.run("/simulations/projects-together", { projects: chosen })}>
          {ask.busy ? "Assessing…" : "Assess them together"}</button>
        {chosen.length < 2 && <p className="text-muted mt-2 text-xs">Choose at least two.</p>}
        <ViewerNote />
        {ask.error && <Problem>{ask.error}</Problem>}
      </Section>
      <div aria-live="polite">
        {ask.data && !ask.busy && <>
          {!asked && <p className="text-inferred mb-4">The answer below still shows your earlier choice.</p>}
          <Joint a={ask.data} />
        </>}
      </div>
    </>
  );
}

function Joint({ a }: { a: TogetherAnswer }) {
  const names = new Map(a.projects.map((p) => [p.id, p.name]));
  return (
    <>
      <Section title="What only happens together" status="simulated">
        {a.only_together.length === 0 && <p>Nothing. Together these projects do what their single assessments already say.</p>}
        <ul className="space-y-6">
          {a.only_together.map((x) => (
            <li key={x.kind + x.subject + x.detail}>
              <p className="mb-1">{x.subject.includes(":") ? <Id>{x.subject}</Id> : x.subject} <span className="text-danger">{KINDS[x.kind]}</span> {x.detail.includes(" ") ? x.detail : <Id>{x.detail}</Id>}</p>
              {x.route.length > 1 && <Chain links={x.route.map((id) => ({ id }))} color={COLOR.simulated} dash={DASH.simulated} />}
              <p className="text-muted text-xs">{x.needs.length ? `It takes ${x.needs.map((id) => names.get(id) ?? id).join(" and ")}. Leaving out any one of them avoids it.` : "Several combinations of these projects lead to it, so leaving out one is not enough."}</p>
            </li>
          ))}
        </ul>
      </Section>
      <Section title="All of them together" status="simulated">
        <p className="mb-4 text-lg"><Verdict verdict={a.verdict} /></p>
        <div className="mb-5 flex flex-wrap gap-10">
          <Figure value={`+${a.added_exposure}`} label="exposure added" alarming={a.added_exposure > 0} />
          <Figure value={a.removed_exposure ? `−${a.removed_exposure}` : 0} label="exposure removed" />
        </div>
        <Gates gates={a.gates} />
        <Assumptions items={a.assumptions} />
      </Section>
    </>
  );
}
