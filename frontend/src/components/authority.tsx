"use client";

import Link from "next/link";
import { useState } from "react";
import { Figure, Id, Problem, Section, Wait } from "./basics";
import { Chain, type Link as ChainLink } from "./chain";
import { Evidence } from "./evidence";
import { Investigation } from "./investigation";
import { count, day, identityPath, percent, words } from "@/lib/format";
import type { Authority, HeldPermission, Identity, Lineage } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export function AuthorityScreen() {
  return (
    <Investigation title="Authority DNA" question="What can this identity really do, where did each power come from, and did anyone approve it?">
      {(id) => <Dna id={id} />}
    </Investigation>
  );
}

function Dna({ id }: { id: string }) {
  const identity = useApi<Identity>(identityPath(id));
  const authority = useApi<Authority>(identityPath(id, "/authority"));
  if (identity.error) return <Problem>{identity.error}</Problem>;
  return (
    <>
      <Wait on={identity}>{(i) => <Who identity={i} />}</Wait>
      <Wait on={authority}>{(a) => <Powers authority={a} />}</Wait>
    </>
  );
}

function Who({ identity: i }: { identity: Identity }) {
  return (
    <Section title={i.id} aside={<Link className="button" href={`/rehearsal?identity=${encodeURIComponent(i.id)}`}>Rehearse a breach</Link>}>
      <dl className="grid max-w-2xl grid-cols-[8rem_1fr] gap-y-1.5">
        <dt className="text-muted">Kind</dt><dd>{words(i.type)}</dd>
        <dt className="text-muted">Purpose</dt><dd>{i.purpose || <span className="text-danger">none on record</span>}</dd>
        {i.type !== "human" && <><dt className="text-muted">Owner</dt><dd>{i.owner ? <Id>{i.owner}</Id> : <span className="text-danger">nobody is accountable</span>}</dd></>}
        <dt className="text-muted">{i.registered ? "Registered" : "First seen in logs"}</dt><dd>{day(i.created_at)}</dd>
      </dl>
      {i.issues.length > 0 && (
        <ul className="mt-4 space-y-2">
          {i.issues.map((x) => <li key={x.rule}><span className="text-danger">{words(x.rule)}:</span> {x.detail}. <Evidence ids={x.evidence} /></li>)}
        </ul>
      )}
    </Section>
  );
}

const nameOf = (p: HeldPermission) => `${p.resource}#${p.action}`;

function Powers({ authority: a }: { authority: Authority }) {
  // Start with the permission that matters most, so the screen answers its question at once
  const worst = [...a.permissions].sort((x, y) => y.unapproved_weight - x.unapproved_weight)[0];
  const [chosen, setChosen] = useState(worst && nameOf(worst));
  if (!a.permissions.length) return <Section title="Permissions"><p className="text-muted">This identity holds no permissions today.</p></Section>;
  const total = a.approved_weight + a.unapproved_weight;
  const permission = a.permissions.find((p) => nameOf(p) === chosen);
  return (
    <>
      <Section title="Authority inflation">
        <div className="flex flex-wrap items-end gap-8">
          <Figure value={percent(a.unapproved_share)} label="of its authority has no valid approval" alarming={a.unapproved_share > 0} />
          <p className="text-muted max-w-lg">
            {a.unapproved_weight} of {total} points. A permission&apos;s points are how powerful the action is times how sensitive the target is.
            The weights are this prototype&apos;s own judgement, not an industry standard.
          </p>
        </div>
      </Section>
      <Section title={`Permissions it holds (${a.permissions.length})`}>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="table-head"><tr><th>Permission</th><th>How it arrived</th><th>Approved</th><th className="text-right">Unapproved points</th></tr></thead>
            <tbody>
              {a.permissions.map((p) => {
                const name = nameOf(p);
                return (
                  <tr key={name} className={`border-line border-b ${name === chosen ? "bg-raised" : ""}`}>
                    <td className="py-2 pr-4"><button type="button" aria-pressed={name === chosen} className="text-left hover:underline" onClick={() => setChosen(name)}><Id>{name}</Id></button></td>
                    <td className="pr-4">{p.chain.length > 1 ? `inherited through ${count(p.chain.length - 1, "step")}` : p.basis === "observed" ? "no grant on record, seen in use" : "given directly"}</td>
                    <td className={`pr-4 ${p.approved ? "" : "text-danger"}`}>{p.approved ? "yes" : "no"}</td>
                    <td className="text-right tabular-nums">{p.unapproved_weight || ""}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Section>
      {permission && <Story id={a.identity} permission={permission} />}
    </>
  );
}

function Story({ id, permission: p }: { id: string; permission: HeldPermission }) {
  const lineage = useApi<Lineage>(identityPath(id, `/lineage?resource=${encodeURIComponent(p.resource)}&action=${encodeURIComponent(p.action)}`));
  return (
    <Section title={`Where ${nameOf(p)} came from`}>
      <Wait on={lineage}>{(l) => {
        const steps: ChainLink[] = l.chain.map((s) => ({
          id: s.identity, alarming: s.approval === null,
          note: s.approval ? <>approved: <Evidence ids={[s.approval]} /></> : s.identity === l.approval_lost_at ? "approval ends here" : "not approved",
        }));
        if (l.accountable_human) steps.unshift({ id: l.accountable_human, note: "accountable person" });
        return (
          <>
            <Chain links={steps} />
            {!l.accountable_human && <p className="text-danger mt-3">Nobody is accountable for where this began.</p>}
            <p className="mt-4">
              {l.approval_lost_at
                ? <><Id>{l.approval_lost_at}</Id> is the first holder without approval{l.approval_lost_at === id ? "." : ", and it passed the permission on."}</>
                : "Every holder in this chain is approved."}{" "}
              {l.times_used ? `This identity used it ${count(l.times_used, "time")}.` : "The logs never show this identity using it."}
            </p>
            <p className="mt-2"><span className="text-muted">Evidence: </span><Evidence ids={l.evidence} show={6} /></p>
          </>
        );
      }}</Wait>
    </Section>
  );
}
