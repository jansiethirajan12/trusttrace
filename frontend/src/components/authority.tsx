"use client";

import Link from "next/link";
import { useState } from "react";
import { Figure, Id, Problem, Section, Wait } from "./basics";
import { Chain, type Link as ChainLink } from "./chain";
import { Evidence } from "./evidence";
import { Investigation } from "./investigation";
import { count, day, identityPath, percent, words } from "@/lib/format";
import type { Authority, Delegation, HeldPermission, Identity, Instance, Lineage } from "@/lib/types";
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
      <Delegations id={id} />
      <Copies id={id} />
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
        {i.credentials.length > 0 && <><dt className="text-muted">Credentials</dt><dd>{i.credentials.map((c) => (
          <div key={c.id}><Evidence ids={[c.id]} /> <span className="text-muted text-xs">since {day(c.created_at)}, {c.expires_at ? `expires ${day(c.expires_at)}` : "no end date"}{c.stored_in ? `, kept in ${c.stored_in}` : ""}</span></div>
        ))}</dd></>}
      </dl>
      {i.issues.length > 0 && (
        <ul className="mt-4 space-y-2">
          {i.issues.map((x) => <li key={x.id}><Link className="text-danger underline underline-offset-3" href={`/investigations?identity=${encodeURIComponent(i.id)}&problem=${x.id}`}>{words(x.rule)}</Link>: {x.detail}. <Evidence ids={x.evidence} /></li>)}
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
            <thead className="table-head"><tr><th>Permission</th><th>Data</th><th>How it arrived</th><th>Approved</th><th className="text-right">Unapproved points</th></tr></thead>
            <tbody>
              {a.permissions.map((p) => {
                const name = nameOf(p);
                return (
                  <tr key={name} className={`border-line border-b ${name === chosen ? "bg-raised" : ""}`}>
                    <td className="py-2 pr-4"><button type="button" aria-pressed={name === chosen} className="text-left hover:underline" onClick={() => setChosen(name)}><Id>{name}</Id></button></td>
                    <td className="pr-4">{p.data_class ?? <span className="text-muted">none</span>}</td>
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
            <Facts l={l} />
            <p className="mt-2"><span className="text-muted">Evidence: </span><Evidence ids={l.evidence} show={6} /></p>
          </>
        );
      }}</Wait>
    </Section>
  );
}

/** Identity, running copy, credential and mandate are different things, so each has its own line. */
function Facts({ l }: { l: Lineage }) {
  const none = <span className="text-muted">none on record</span>;
  return (
    <dl className="mt-4 grid max-w-3xl grid-cols-[11rem_1fr] gap-y-1.5">
      <dt className="text-muted">Used by</dt><dd><Id>{l.identity}</Id>{l.instances.length > 0 && <span className="text-muted"> through {count(l.instances.length, "running copy", "running copies")}</span>}</dd>
      <dt className="text-muted">Delegated by</dt><dd>{l.delegated_by ? <Id>{l.delegated_by}</Id> : "nobody, it holds this itself"}</dd>
      <dt className="text-muted">Credentials</dt><dd>{l.credentials.length ? <Evidence ids={l.credentials} /> : none}</dd>
      <dt className="text-muted">Target</dt><dd>{words(l.target.type)}, criticality {l.target.criticality} of 5{l.target.data_class ? `, ${l.target.data_class} data` : ""}</dd>
      <dt className="text-muted">Business depends on it</dt><dd>{l.capabilities.length ? l.capabilities.map((c) => <div key={c.id}><Id>{c.id}</Id></div>) : none}</dd>
      {l.other_sources.length > 0 && <><dt className="text-danger">Also comes from</dt><dd><Evidence ids={l.other_sources} /> <span className="text-muted text-xs">Ending one route alone changes nothing.</span></dd></>}
    </dl>
  );
}

function Delegations({ id }: { id: string }) {
  const rows = useApi<Delegation[]>(`/delegations?identity=${encodeURIComponent(id)}`);
  return (
    <Section title="Does each delegation pass on less than it could?">
      <Wait on={rows}>{(all) => all.length === 0 ? <p className="text-muted">This identity neither gives nor receives a delegation.</p> : (
        <ul className="space-y-4">
          {all.map((d) => (
            <li key={d.id}>
              <p><Id>{d.parent}</Id> <span className="text-muted">to</span> <Id>{d.child}</Id>: <span className={d.verdict === "within limits" ? "text-observed" : "text-danger"}>{d.verdict}</span></p>
              <p className="text-muted text-xs">
                Passes on {count(d.received.length, "permission")}, keeps back {d.withheld.length}. {d.attenuates ? "" : "Nothing was reduced on the way. "}
                {d.beyond_parent.length > 0 && `The giver never had ${d.beyond_parent.join(", ")}. `}
                {d.unapproved.length > 0 && `Not approved for the receiver: ${d.unapproved.join(", ")}. `}<Evidence ids={d.evidence} />
              </p>
            </li>
          ))}
        </ul>
      )}</Wait>
    </Section>
  );
}

function Copies({ id }: { id: string }) {
  const copies = useApi<Instance[]>(identityPath(id, "/instances"));
  if (copies.data?.length === 0) return null; // people and service accounts have no running copies
  return (
    <Section title="Running copies">
      <p className="text-muted mb-3">All copies share the identity and its permissions. A copy that is missing from the inventory needs an explanation.</p>
      <Wait on={copies}>{(all) => (
        <ul className="max-h-64 space-y-1.5 overflow-y-auto">
          {all.map((c) => (
            <li key={c.id}>
              <Id>{c.id}</Id> <span className="text-muted text-xs">
                {c.in_inventory ? `on ${c.host}, ${day(c.started_at!)} to ${c.ended_at ? day(c.ended_at) : "today"}, ` : <span className="text-danger">not in the inventory, </span>}{count(c.events, "log line")}
              </span>
            </li>
          ))}
        </ul>
      )}</Wait>
    </Section>
  );
}
