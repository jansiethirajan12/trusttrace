"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { useMayAct, ViewerNote } from "../account";
import { Problem } from "../basics";
import { words } from "@/lib/format";
import type { GovernanceField, GovernanceModel, RegisterRecord, RegisterRow } from "@/lib/types";
import { useAction } from "@/lib/use-api";

type Values = Record<string, string | boolean | null>;

/** The frame of every form here: a reason is always asked for, and a refusal by the server is shown as it is. */
export function Form({ path, body, button, onDone, children, ready = true, noReason }: { path: string; body: () => object; button: string; onDone: () => void; children?: ReactNode; ready?: boolean; noReason?: boolean }) {
  const [reason, setReason] = useState("");
  const send = useAction<unknown>();
  const mayAct = useMayAct();
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (await send.run(path, noReason ? body() : { ...body(), reason })) onDone();
  }
  return (
    <form onSubmit={submit} className="mt-2 max-w-3xl space-y-4">
      {children}
      {!noReason && <label className="block"><span className="label">Why? It is kept in the history</span>
        <input className="field" required maxLength={2000} value={reason} onChange={(e) => setReason(e.target.value)} /></label>}
      <button className="button" disabled={!mayAct || !ready || send.busy}>{send.busy ? "Saving…" : button}</button>
      <ViewerNote />
      {send.error && <Problem>{send.error}</Problem>}
    </form>
  );
}

export function ReasonForm({ path, button, onDone }: { path: string; button: string; onDone: () => void }) {
  return <Form path={path} body={() => ({})} button={button} onDone={onDone} />;
}

function People({ label, value, records, onChange, required }: { label: string; value: string; records: RegisterRow[]; onChange: (id: string) => void; required?: boolean }) {
  return (
    <label><span className="label">{label}</span>
      <select className="field" required={required} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose a person</option>
        {records.filter((r) => r.id.startsWith("human:") && r.status === "active").map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
      </select></label>
  );
}

function FieldInput({ field: f, value, records, onChange }: { field: GovernanceField; value: string | boolean | null; records: RegisterRow[]; onChange: (v: string | boolean) => void }) {
  const label = f.label + (f.required ? "" : " (optional)");
  const text = typeof value === "string" ? value : "";
  if (f.type === "flag") return <label className="flex items-center gap-2 self-end py-1.5"><input type="checkbox" checked={value === true} onChange={(e) => onChange(e.target.checked)} />{label}</label>;
  if (f.type === "person") return <People label={label} value={text} records={records} onChange={onChange} required={f.required} />;
  if (f.type === "choice") return (
    <label><span className="label">{label}</span>
      <select className="field" required={f.required} value={text} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose</option>{f.options.map((o) => <option key={o} value={o}>{words(o)}</option>)}
      </select></label>
  );
  return <label><span className="label">{label}</span><input className="field" type={f.type === "date" ? "date" : "text"} required={f.required} maxLength={2000} value={text} onChange={(e) => onChange(e.target.value)} /></label>;
}

/** Results of decisions, such as "approved by", are not offered: the server would refuse them. */
const open = (fields: GovernanceField[]) => fields.filter((f) => !f.decided);
const empty = (fields: GovernanceField[]): Values => Object.fromEntries(open(fields).map((f) => [f.name, f.type === "flag" ? false : ""]));

export function NewRecordForm({ model, base, records, onDone }: { model: GovernanceModel; base: string; records: RegisterRow[]; onDone: (id: string) => void }) {
  const [kind, setKind] = useState(model.kinds.find((k) => k.name === "application") ?? model.kinds[0]!);
  const [id, setId] = useState("");
  const [name, setName] = useState("");
  const [values, setValues] = useState<Values>(() => empty(kind.fields));
  function choose(next: string) {
    const k = model.kinds.find((x) => x.name === next)!;
    setKind(k);
    setValues(empty(k.fields));
  }
  return (
    <Form path={`${base}/records`} button={`Register ${kind.label.toLowerCase()}`} onDone={() => onDone(id)} body={() => ({ kind: kind.name, id, name, values })}>
      <p className="text-muted">{kind.meaning}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="label">Kind</span><select className="field" value={kind.name} onChange={(e) => choose(e.target.value)}>{model.kinds.map((k) => <option key={k.name} value={k.name}>{k.label}</option>)}</select></label>
        <label><span className="label">Id, starting with {kind.prefixes.map((p) => `${p}:`).join(" or ")}</span><input className="field font-mono" required maxLength={80} value={id} onChange={(e) => setId(e.target.value)} /></label>
        <label><span className="label">Name</span><input className="field" required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></label>
        {open(kind.fields).map((f) => <FieldInput key={f.name} field={f} value={values[f.name] ?? ""} records={records} onChange={(v) => setValues({ ...values, [f.name]: v })} />)}
      </div>
    </Form>
  );
}

/** Sends only what was changed, and the version it is based on. So nobody overwrites a change they have not seen. */
export function ChangeForm({ r, path, model, records, onDone }: { r: RegisterRecord; path: string; model: GovernanceModel; records: RegisterRow[]; onDone: () => void }) {
  // A person changes the department by moving, which is part of Access Governance
  const fields = open(model.kinds.find((k) => k.name === r.kind)!.fields).filter((f) => !(f.name === "department" && r.id.startsWith("human:")));
  const [name, setName] = useState(r.name);
  const [values, setValues] = useState<Values>(() => ({ ...empty(fields), ...Object.fromEntries(fields.map((f) => [f.name, r.values[f.name] ?? (f.type === "flag" ? false : "")])) }));
  const body = () => ({
    version: r.version, ...(name !== r.name && { name }),
    values: Object.fromEntries(Object.entries(values).filter(([k, v]) => v !== (r.values[k] ?? ""))),
  });
  return (
    <Form path={`${path}/changes`} button="Save the change" onDone={onDone} body={body}>
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="label">Name</span><input className="field" required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></label>
        {fields.map((f) => <FieldInput key={f.name} field={f} value={values[f.name] ?? ""} records={records} onChange={(v) => setValues({ ...values, [f.name]: v })} />)}
      </div>
    </Form>
  );
}

/** Offers only connections that the server knows, in both directions, written as the beginning of a sentence. */
export function ConnectForm({ r, base, model, records, onDone }: { r: RegisterRecord; base: string; model: GovernanceModel; records: RegisterRow[]; onDone: () => void }) {
  const options = model.relations.flatMap((x) => [...(x.source === r.kind ? [{ ...x, out: true }] : []), ...(x.target === r.kind ? [{ ...x, out: false }] : [])]);
  const [chosen, setChosen] = useState(0);
  const [other, setOther] = useState("");
  const [basis, setBasis] = useState("declared");
  const relation = options[chosen]!;
  const label = (kind: string) => model.kinds.find((k) => k.name === kind)!.label.toLowerCase();
  const wanted = relation.out ? relation.target : relation.source;
  return (
    <Form path={`${base}/links`} button="Connect" onDone={onDone}
      body={() => ({ relation: relation.name, source: relation.out ? r.id : other, target: relation.out ? other : r.id, basis })}>
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="label">Connection</span><select className="field" value={chosen} onChange={(e) => { setChosen(Number(e.target.value)); setOther(""); }}>
          {options.map((o, i) => <option key={i} value={i}>{o.out ? `${r.name} ${o.says} … (${label(o.target)})` : `… (${label(o.source)}) ${o.says} ${r.name}`}</option>)}</select></label>
        <label><span className="label">Which {label(wanted)}?</span><select className="field" required value={other} onChange={(e) => setOther(e.target.value)}>
          <option value="">Choose</option>{records.filter((x) => x.kind === wanted && x.id !== r.id).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
        <label><span className="label">How is it known?</span><select className="field" value={basis} onChange={(e) => setBasis(e.target.value)}>
          <option value="declared">Somebody responsible said so</option><option value="observed">It was seen in a log or document</option><option value="inferred">It is a guess</option></select></label>
      </div>
    </Form>
  );
}

export function OwnerForm({ r, path, records, onDone }: { r: RegisterRecord; path: string; records: RegisterRow[]; onDone: () => void }) {
  const [role, setRole] = useState(r.roles.find((x) => !r.owners.some((o) => o.role === x && !o.until)) ?? r.roles[0]!);
  const [owner, setOwner] = useState("");
  return (
    <Form path={`${path}/owner`} button="Name this owner" onDone={onDone} body={() => ({ role, owner })}>
      <p className="text-muted">It applies from today on. The earlier owner stays on record. An approval is not recorded yet, and the record says so.</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="label">Role</span><select className="field" value={role} onChange={(e) => setRole(e.target.value)}>{r.roles.map((x) => <option key={x} value={x}>{words(x)}</option>)}</select></label>
        <People label="New owner" value={owner} records={records} onChange={setOwner} required />
      </div>
    </Form>
  );
}
