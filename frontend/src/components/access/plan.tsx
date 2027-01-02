"use client";

import { useState } from "react";
import { Section, Wait } from "../basics";
import { Step, useDesk } from "./acting";
import { count } from "@/lib/format";
import type { AccessPlan, AccessView } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const GROUPS = [
  { action: "remove", title: "Ends at once" }, { action: "keep", title: "Can stay" }, { action: "request", title: "New, and needs an approval first" },
] as const;

/** Moving and leaving: first the whole plan with its reasons, and only then the button. */
export function Planner({ x }: { x: AccessView }) {
  const { base, summary } = useDesk();
  const [choice, setChoice] = useState("");
  const roles = summary.roles.filter((r) => r.types.includes(x.type));
  const person = ["employee", "contractor", "third-party"].includes(x.type);
  const query = choice === "leaving" ? "leaving=true" : `role=${encodeURIComponent(choice)}`;
  const plan = useApi<AccessPlan>(choice ? `${base}/identities/${encodeURIComponent(x.id)}/plan?${query}` : null);
  return (
    <>
      <label className="block"><span className="label">What changes for {x.name}?</span>
        <select className="field max-w-md" value={choice} onChange={(e) => setChoice(e.target.value)}>
          <option value="">Nothing. Choose to see a plan</option>
          {x.status === "active" && roles.map((r) => <option key={r.id} value={r.id}>New job: {r.name}{r.department && `, ${r.department}`}</option>)}
          <option value="leaving">{person ? "Leaves the bank" : "Is switched off for good"}</option>
        </select></label>
      {choice && <div className="mt-5"><Wait on={plan}>{(p) => <PlanText key={p.seal} p={p} x={x} choice={choice} onDone={() => setChoice("")} />}</Wait></div>}
    </>
  );
}

function Lines({ title, items }: { title: string; items: string[] }) {
  return items.length > 0 && <div><h3 className="font-medium">{title}</h3><ul className="list-disc pl-5">{items.map((t) => <li key={t}>{t}</li>)}</ul></div>;
}

export function PlanText({ p, x, choice, onDone }: { p: AccessPlan; x: AccessView; choice: string; onDone: () => void }) {
  return (
    <div className="max-w-3xl space-y-5">
      <p className="text-muted">This is a plan. Nothing has changed yet.</p>
      <Lines title="What it means" items={p.implications} />
      {GROUPS.map((g) => {
        const mine = p.items.filter((i) => i.action === g.action);
        return mine.length > 0 && (
          <div key={g.action}>
            <h3 className="mb-2 font-medium">{g.title}</h3>
            <ul className="space-y-3">{mine.map((i) => (
              <li key={i.what}>
                <p>{i.what}</p>
                <p className="text-muted">{i.why}</p>
                <dl className="text-muted grid gap-x-4 text-xs sm:grid-cols-[9rem_1fr]">
                  <dt>Allows</dt><dd>{i.permissions.join(", ")}</dd>
                  {i.privileged.length > 0 && <><dt>Far-reaching</dt><dd>{i.privileged.join(", ")}</dd></>}
                  <dt>Applications</dt><dd>{i.applications.join(", ")}</dd>
                  <dt>Answers for it</dt><dd>{i.owners.join(", ") || "nobody is on record"}</dd>
                  <dt>Approval</dt><dd>{i.approval}</dd>
                  <dt>Last review</dt><dd>{i.confirmation}</dd>
                </dl>
              </li>
            ))}</ul>
          </div>
        );
      })}
      {!p.items.length && <p>There is no access to end.</p>}
      <Lines title="Two duties in one hand, if the old access stayed" items={p.conflicts_if_nothing_removed} />
      {p.conflicts_afterwards.length > 0
        ? <Lines title="Two duties in one hand, even after the change" items={p.conflicts_afterwards} />
        : <p>After the change, no forbidden pair of duties is in one hand.</p>}
      <Lines title="Others lose this too" items={p.passed_on} />
      <Lines title="May be asked for later, for a limited time" items={p.possible} />
      <Lines title="Needs a new owner" items={p.responsibilities} />
      <Lines title="Needs a new line manager" items={p.reports} />
      <Section title="Carry it out">
        <p className="text-muted">Can be done by {p.allowed.map((a) => a.name).join(", ") || "nobody at the moment"}. If the records have changed since you read the plan, the server refuses.</p>
        <Step path={`/identities/${encodeURIComponent(x.id)}/changes`} button={p.kind === "leaver" ? `End ${count(p.items.length, "access right")} and close the account` : "Carry out this plan"}
          body={choice === "leaving" ? { seal: p.seal, leaving: true } : { seal: p.seal, role: choice }} onDone={onDone} />
      </Section>
    </div>
  );
}
