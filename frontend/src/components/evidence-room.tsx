"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Assumptions, Figure, Id, Problem, Provenance, Section, Wait } from "./basics";
import { AssessmentView } from "./changes/assessment-view";
import { Chain } from "./chain";
import { Evidence } from "./evidence";
import { Result } from "./rehearsal/contain";
import { download } from "@/lib/api";
import { count, day, moment, percent, words } from "@/lib/format";
import type { Assessment, FindingRow, FoundRelationship, IdentityFinding, LedgerEntry, RecordCheck, Verification } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export function EvidenceRoom() {
  const router = useRouter();
  const chosen = useSearchParams().get("entry");
  const findings = useApi<FindingRow[]>("/findings");
  return (
    <div className="flex h-full flex-col lg:flex-row">
      <aside aria-label="Recorded findings" className="border-line max-h-72 shrink-0 overflow-y-auto border-b p-2 lg:max-h-none lg:w-72 lg:border-r lg:border-b-0">
        <Wait on={findings}>{(rows) => rows.length ? (
          <ul>{rows.map((f) => (
            <li key={f.seq}><button type="button" aria-current={String(f.seq) === chosen || undefined} onClick={() => router.push(`/evidence?entry=${f.seq}`, { scroll: false })}
              className="hover:bg-raised aria-[current]:bg-raised block w-full rounded px-3 py-2 text-left">
              <Id>{f.subject}</Id><span className="text-muted block text-xs">entry {f.seq}, {day(f.recorded_at)}, by {f.recorded_by}</span>
            </button></li>
          ))}</ul>
        ) : <p className="text-muted p-3">Nothing is recorded yet. Rehearse a breach, then record the finding.</p>}</Wait>
      </aside>
      <div className="min-w-0 flex-1 overflow-y-auto p-6">
        <header className="mb-6">
          <h1 className="text-xl font-semibold">Evidence Room</h1>
          <p className="text-muted">What was found, what it rests on, and whether anyone altered it since.</p>
        </header>
        <div className="max-w-5xl">{chosen && /^\d+$/.test(chosen) ? <Entry key={chosen} seq={chosen} /> : <Integrity />}</div>
      </div>
    </div>
  );
}

/** Recalculates the hash chain. Comparing with a hash kept elsewhere also catches a ledger that was rebuilt completely. */
function Integrity() {
  const [saved, setSaved] = useState("");
  const [asked, setAsked] = useState("");
  const check = useApi<Verification>(asked ? `/ledger/verify?expected_head=${encodeURIComponent(asked)}` : "/ledger/verify");
  return (
    <Section title="Is the ledger intact?">
      <Wait on={check}>{(v) => (
        <>
          <p className={`text-lg ${v.intact ? "text-observed" : "text-danger"}`}><span aria-hidden="true">{v.intact ? "✓" : "✕"}</span> {v.intact ? "Intact" : "Altered"}: {v.message}</p>
          <p className="mt-4 mb-1">Hash of the latest entry:</p>
          <p className="font-mono text-xs break-all">{v.head}</p>
          <p className="text-muted mt-2 max-w-2xl">{v.note}</p>
        </>
      )}</Wait>
      <form className="mt-6 max-w-2xl" onSubmit={(e) => { e.preventDefault(); if (saved.trim() === asked) check.reload(); else setAsked(saved.trim()); }}>
        <label htmlFor="saved" className="label">Compare with a hash you saved earlier (optional)</label>
        <div className="flex gap-2"><input id="saved" className="field font-mono" value={saved} onChange={(e) => setSaved(e.target.value)} /><button className="button-quiet shrink-0">Check again</button></div>
        <p className="text-muted mt-1 text-xs">It must be the hash of the latest entry. Recording something new changes it.</p>
      </form>
      <Records />
    </Section>
  );
}

/** The ledger protects conclusions. This checks what they rest on: the stored records themselves. */
function Records() {
  const checks = useApi<RecordCheck[]>("/snapshots/verify");
  return (
    <div className="mt-8">
      <h3 className="mb-2 font-medium">Are the source records unchanged?</h3>
      <Wait on={checks}>{(all) => (
        <ul className="space-y-1.5">{all.map((c) => (
          <li key={c.label}><span className="font-mono text-xs">{c.label}</span> <span className={c.intact ? "text-observed" : c.intact === false ? "text-danger" : "text-muted"}>{c.message}</span></li>
        ))}</ul>
      )}</Wait>
    </div>
  );
}

/** The entry with every record it cites and the state of the ledger, for somebody without access to TrustTrace. */
function Export({ seq }: { seq: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const save = async (format: "pdf" | "json") => {
    setBusy(true);
    setError(undefined);
    await download(`/findings/${seq}/package?format=${format}`, `trusttrace-package-${seq}.${format}`).catch((e: Error) => setError(e.message));
    setBusy(false);
  };
  return (
    <div className="flex flex-wrap items-center gap-2">
      {error && <Problem>{error}</Problem>}
      <button type="button" className="button-quiet" disabled={busy} onClick={() => save("pdf")}>Download as PDF</button>
      <button type="button" className="button-quiet" disabled={busy} onClick={() => save("json")}>Download as JSON</button>
    </div>
  );
}

function Entry({ seq }: { seq: string }) {
  const entry = useApi<LedgerEntry>(`/findings/${seq}`);
  return (
    <Wait on={entry}>{(e) => {
      const f = e.payload.finding;
      return (
        <>
          <Section title={`Entry ${e.seq}`} aside={<Export seq={seq} />}>
            <dl className="grid grid-cols-[9rem_1fr] gap-y-1.5">
              <dt className="text-muted">Recorded</dt><dd>{moment(e.recorded_at)} by {e.payload.recorded_by}</dd>
              <dt className="text-muted">Company snapshot</dt><dd className="font-mono text-xs">{e.payload.snapshot}</dd>
              <dt className="text-muted">Hash</dt><dd className="font-mono text-xs break-all">{e.hash}</dd>
              <dt className="text-muted">Previous hash</dt><dd className="font-mono text-xs break-all">{e.previous}</dd>
            </dl>
          </Section>
          {"identity" in f ? <Finding f={f} /> : <AssessmentView a={f as Assessment} />}
        </>
      );
    }}</Wait>
  );
}

function Finding({ f }: { f: IdentityFinding }) {
  const { observed: o, calculated: c, simulated: s } = f;
  return (
    <>
      <Section title="What the records and logs show" status="observed">
        <p className="mb-4"><Id>{f.identity}</Id> <span className="text-muted">matched {f.rules.length ? f.rules.map(words).join(", ") : "no rule"}</span></p>
        <ul className="space-y-2">{o.issues.map((i) => <li key={i.rule + i.detail}>{words(i.rule)}: {i.detail}. <Evidence ids={i.evidence} />{i.why && <p className="text-muted text-xs">Severity {i.severity}, {percent(i.confidence!)} confidence. {i.why}</p>}</li>)}</ul>
        <Links items={o.relationships} />
        {o.lineage.map((l) => (
          <div key={l.permission} className="mt-5">
            <p className="mb-2"><Id>{l.permission}</Id> <span className="text-muted">{l.times_used ? `used ${count(l.times_used, "time")}` : "never used"}</span> <Evidence ids={l.evidence} /></p>
            <Chain links={l.chain.map((id) => ({ id, alarming: id === l.approval_lost_at, note: id === l.approval_lost_at ? "approval ends here" : undefined }))} />
          </div>
        ))}
      </Section>
      {f.inferred.relationships.length > 0 && <Section title="What was only deduced" status="inferred"><Links items={f.inferred.relationships} /></Section>}
      <Section title="What was calculated from it">
        <div className="flex flex-wrap gap-10">
          <Figure value={percent(c.authority_inflation)} label="of its authority has no valid approval" />
          <Figure value={c.drift.score} label="trust drift, 0 to 100" />
          <Figure value={c.trust_debt} label="trust debt points" />
        </div>
      </Section>
      <Section title="What the rehearsal showed" status="simulated">
        <p className="mb-4">{count(s.path_count, "route")}{s.path_count_is_minimum ? " or more" : ""} to {Object.keys(s.targets).map((t) => <span key={t} className="mr-3"><Id>{t}</Id></span>)}</p>
        {s.business_impact && <Impact of={s.business_impact} />}
        {s.recommendation ? <><p className="text-muted mb-1">Recommended</p><Result outcome={s.recommendation} /></> : <p>No fix was recommended.</p>}
        <Assumptions items={f.assumptions} />
      </Section>
    </>
  );
}

/** The same result in business terms. Entries recorded before this existed do not have it. */
function Impact({ of }: { of: NonNullable<IdentityFinding["simulated"]["business_impact"]> }) {
  const parts: [string, { id: string; note: string }[]][] = [
    ["Services it could disrupt", of.services_disrupted.map((x) => ({ id: x.id, note: `criticality ${x.criticality}` }))],
    ["Data it could read", of.data_exposed.map((x) => ({ id: x.id, note: x.data_class }))],
    ["Would feel the effects", of.would_feel_it.map((x) => ({ id: x.id, note: "" }))]];
  return (
    <dl className="mb-5 grid gap-x-6 gap-y-1.5 sm:grid-cols-[14rem_1fr]">
      {parts.map(([name, items]) => (
        <div key={name} className="contents"><dt className="text-muted">{name}</dt>
          <dd>{items.length ? items.map((x) => <span key={x.id} className="mr-4"><Id>{x.id}</Id> <span className="text-muted text-xs">{x.note}</span></span>) : "none"}</dd></div>
      ))}
    </dl>
  );
}

function Links({ items }: { items: FoundRelationship[] }) {
  return (
    <ul className="mt-3 space-y-3">
      {items.map((r) => (
        <li key={r.from + r.to + r.kind}>
          <Id>{r.from}</Id> <span className="text-muted">{words(r.kind)}</span> <Id>{r.to}</Id>{r.confidence < 1 && <> <Provenance status="inferred" /> {percent(r.confidence)} confidence</>}
          <p className="text-muted text-xs">{r.explanation}. Seen {day(r.first_seen)} to {day(r.last_seen)}. <Evidence ids={r.evidence} /></p>
        </li>
      ))}
    </ul>
  );
}
