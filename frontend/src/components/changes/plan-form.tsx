"use client";

import { useState, type FormEvent } from "react";
import { ViewerNote, useMayAct } from "../account";
import { Problem, Section, Wait } from "../basics";
import { AssessmentView } from "./assessment-view";
import { words } from "@/lib/format";
import { EMPTY, KINDS, toPlan, type Draft, type Row } from "@/lib/plan";
import type { Assessment, TrustGraph } from "@/lib/types";
import { useAction, useApi } from "@/lib/use-api";

interface Column { key: string; label: string; options?: string[]; list?: string; optional?: boolean }
type Part = "items" | "permissions" | "delegations";

const PARTS: { key: Part; title: string; add: string; columns: Column[] }[] = [
  { key: "items", title: "New identities and systems", add: "Add something new", columns: [
    { key: "id", label: "Id, such as svc:new-tool" },
    { key: "type", label: "Kind", options: ["service_account", "ai_agent", "sub_agent", "cloud_workload", "application", "data_asset", "vendor"] },
    { key: "owner", label: "Owner", list: "known-ids", optional: true }, { key: "purpose", label: "Purpose", optional: true },
    { key: "runs_as", label: "Runs as (systems only)", list: "known-ids", optional: true }] },
  { key: "permissions", title: "New permissions", add: "Add a permission", columns: [
    { key: "identity", label: "Who gets it", list: "known-ids" }, { key: "resource", label: "On what", list: "known-ids" },
    { key: "action", label: "May", options: ["read", "write", "deploy", "admin"] },
    { key: "approver", label: "Approved by", list: "known-ids", optional: true }] },
  { key: "delegations", title: "Who acts for whom", add: "Add a delegation", columns: [
    { key: "parent", label: "Passes on everything it may do", list: "known-ids" }, { key: "child", label: "To", list: "known-ids" }] },
];

/** Describe a change that does not exist yet and see what it would do. The plan is not stored. */
export function PlanForm() {
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const graph = useApi<TrustGraph>("/graph");
  const trial = useAction<Assessment>();
  const mayAct = useMayAct();
  const empty = PARTS.every((p) => !draft[p.key].length);

  const change = (part: Part, rows: Row[]) => setDraft((d) => ({ ...d, [part]: rows }));
  function submit(event: FormEvent) {
    event.preventDefault();
    void trial.run("/simulations/change", toPlan(draft));
  }

  return (
    <>
      <Section title="Your own plan">
        <form onSubmit={submit} className="space-y-6">
          <p className="max-w-2xl">Describe only what is new. A permission without an approver counts as unapproved. The plan is tried on a copy and is not stored.</p>
          <Wait on={graph}>{(g) => <datalist id="known-ids">{[...draft.items.map((i) => i.id ?? ""), ...g.nodes.map((n) => n.id)].filter(Boolean).map((id) => <option key={id} value={id} />)}</datalist>}</Wait>
          <div className="grid max-w-2xl gap-4 sm:grid-cols-2">
            <label><span className="label">Name</span><input className="field" required maxLength={200} value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></label>
            <label><span className="label">Kind of change</span>
              <select className="field" value={draft.kind} onChange={(e) => setDraft({ ...draft, kind: e.target.value })}>{KINDS.map((k) => <option key={k} value={k}>{words(k)}</option>)}</select></label>
          </div>
          {PARTS.map((p) => (
            <fieldset key={p.key}>
              <legend className="mb-2 font-medium">{p.title}</legend>
              {draft[p.key].map((row, n) => (
                <RowFields key={n} name={`${p.title} ${n + 1}`} columns={p.columns} row={row}
                  onChange={(next) => change(p.key, draft[p.key].map((r, i) => (i === n ? next : r)))}
                  onRemove={() => change(p.key, draft[p.key].filter((_, i) => i !== n))} />
              ))}
              <button type="button" className="button-quiet" onClick={() => change(p.key, [...draft[p.key], Object.fromEntries(p.columns.filter((c) => c.options).map((c) => [c.key, c.options![0]!]))])}>{p.add}</button>
            </fieldset>
          ))}
          <div><button className="button" disabled={!mayAct || empty || trial.busy}>{trial.busy ? "Assessing…" : "Assess this plan"}</button><ViewerNote /></div>
        </form>
        {trial.error && <Problem>{trial.error}</Problem>}
      </Section>
      {trial.data && <AssessmentView a={trial.data} />}
    </>
  );
}

function RowFields({ name, columns, row, onChange, onRemove }: { name: string; columns: Column[]; row: Row; onChange: (row: Row) => void; onRemove: () => void }) {
  return (
    <div role="group" aria-label={name} className="mb-3 flex flex-wrap items-end gap-3">
      {columns.map((c) => (
        <label key={c.key} className="w-48">
          <span className="label">{c.label}{c.optional ? " (optional)" : ""}</span>
          {c.options
            ? <select className="field" value={row[c.key]} onChange={(e) => onChange({ ...row, [c.key]: e.target.value })}>{c.options.map((o) => <option key={o} value={o}>{words(o)}</option>)}</select>
            : <input className="field" list={c.list} required={!c.optional} value={row[c.key] ?? ""} onChange={(e) => onChange({ ...row, [c.key]: e.target.value })} />}
        </label>
      ))}
      <button type="button" className="button-quiet" aria-label={`Remove ${name}`} onClick={onRemove}>Remove</button>
    </div>
  );
}
