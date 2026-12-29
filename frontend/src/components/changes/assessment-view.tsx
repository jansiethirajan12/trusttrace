"use client";

import { Assumptions, COLOR, DASH, Figure, Id, Section } from "../basics";
import { Chain } from "../chain";
import { count, words } from "@/lib/format";
import type { Assessment, Gate } from "@/lib/types";

const VERDICT: Record<string, string> = {
  "ready": "Every security gate passes.",
  "evidence needed": "Nothing known is wrong, but documents that prove it are missing.",
  "not ready": "At least one security gate fails. A person must change the plan or accept the risk.",
};

export function Verdict({ verdict }: { verdict: string }) {
  const sign = verdict === "ready" ? "✓" : verdict === "not ready" ? "✕" : "…";
  return <span className={`whitespace-nowrap ${verdict === "not ready" ? "text-danger" : verdict === "ready" ? "text-observed" : "text-inferred"}`}><span aria-hidden="true">{sign}</span> {verdict}</span>;
}

/** One pre-deployment assessment. Used for stored projects, your own plans and recorded evidence alike. */
export function AssessmentView({ a }: { a: Assessment }) {
  const i = a.impact;
  const missing = a.required_evidence.filter((e) => e.status === "missing");
  return (
    <>
      <Section title={a.name} status="simulated">
        <p className="mb-5 text-lg"><Verdict verdict={a.verdict} /></p>
        <p className="mb-5">{VERDICT[a.verdict]}</p>
        <div className="flex flex-wrap gap-10">
          <Figure value={`+${i.added_exposure}`} label="exposure added" alarming={i.added_exposure > 0} />
          <Figure value={i.removed_exposure ? `−${i.removed_exposure}` : 0} label="exposure removed" />
          <Figure value={i.new_identities.length} label="new identities" />
          <Figure value={i.new_trust_relationships.length} label="new trust relationships" />
        </div>
      </Section>
      <Section title="Security gates"><Gates gates={a.gates} />{a.judged_by && <p className="text-muted mt-3 text-xs">Judged by {a.judged_by}.</p>}</Section>
      {i.reach.length > 0 && (
        <Section title="Who could reach more than today">
          <ul className="space-y-6">
            {i.reach.map((r) => (
              <li key={r.identity}>
                <p className="mb-1"><Id>{r.identity}</Id> <span className="text-muted">{r.is_new ? "is new" : "exists already"}, exposure {r.before} → {r.after}, {count(r.new_path_count, "new route")}</span></p>
                {r.new_paths[0] && <Chain links={r.new_paths[0].nodes.map((id) => ({ id }))} color={COLOR.simulated} dash={DASH.simulated} />}
              </li>
            ))}
          </ul>
          <p className="text-muted mt-3 text-xs">One example route is drawn for each identity. A route means the permissions would allow it, not that anyone could exploit it.</p>
        </Section>
      )}
      {i.disruption.work_that_stops.length > 0 && (
        <Section title="Work that would stop"><ul>{i.disruption.work_that_stops.map((w) => <li key={w.name}>{w.name}{w.documented ? "" : " (not documented, seen in the logs)"}</li>)}</ul></Section>
      )}
      {missing.length > 0 && (
        <Section title={`Documents still missing (${missing.length})`}>
          <ul className="grid gap-x-8 gap-y-2 sm:grid-cols-2">{missing.map((e) => <li key={e.kind + e.about}>{words(e.kind)} for <Id>{e.about}</Id><br /><span className="text-muted text-xs">{e.why}</span></li>)}</ul>
        </Section>
      )}
      {a.safer_version && a.safer_version.changes.length > 0 && (
        <Section title="A safer version of the same plan">
          <ol className="mb-4 list-decimal space-y-2 pl-5">
            {a.safer_version.changes.map((c) => <li key={c.suggestion}>{c.suggestion}. <span className="text-muted">Saves {c.exposure_saved} exposure.</span></li>)}
          </ol>
          <p>Exposure added falls from {i.added_exposure} to {a.safer_version.added_exposure}. Verdict then: <Verdict verdict={a.safer_version.verdict} />.</p>
        </Section>
      )}
      <Section title="Everything new">
        <ul className="grid gap-x-8 gap-y-1.5 sm:grid-cols-2">
          {i.new_trust_relationships.map((r, n) => <li key={n}><Id>{r.source}</Id> <span className="text-muted">{words(r.kind)}</span> <Id>{r.target}</Id> <span className="text-muted text-xs">{r.detail}</span></li>)}
        </ul>
        {!i.new_trust_relationships.length && <p className="text-muted">This plan adds no trust relationship.</p>}
        <Assumptions items={a.assumptions} />
      </Section>
    </>
  );
}

const SIGN: Record<string, [string, string]> = { pass: ["✓", "text-observed"], fail: ["✕", "text-danger"], "not applicable": ["–", "text-muted"] };

export function Gates({ gates }: { gates: Gate[] }) {
  return (
    <ul>
      {gates.map((g) => {
        const [sign, color] = SIGN[g.status] ?? ["…", "text-inferred"];
        return (
          <li key={g.id} className="border-line grid grid-cols-[8rem_1fr] gap-3 border-b py-2.5 last:border-b-0">
            <span className={color}><span aria-hidden="true">{sign}</span> {words(g.status)}</span>
            <div>{g.title}{g.reasons.map((r) => <p key={r} className="text-muted text-xs">{r}</p>)}</div>
          </li>
        );
      })}
    </ul>
  );
}
