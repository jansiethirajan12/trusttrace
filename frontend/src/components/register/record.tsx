"use client";

import { useState } from "react";
import { useMayAct, ViewerNote } from "../account";
import { Id, Problem, Provenance, Section, Wait } from "../basics";
import { Chain } from "../chain";
import { ChangeForm, ConnectForm, OwnerForm, ReasonForm } from "./forms";
import { QuestionText } from "./register";
import { count, day, moment, words } from "@/lib/format";
import type { Affected, GovernanceModel, RecordLink, RegisterRecord, RegisterRow, RegisterTrace } from "@/lib/types";
import { useApi } from "@/lib/use-api";

interface Props { id: string; base: string; model: GovernanceModel; records: RegisterRow[]; onOpen: (id: string) => void; onChanged: () => void }

/** Everything about one record. After a change, both this record and the list beside it are loaded again. */
export function RecordDetails({ id, base, model, records, onOpen, onChanged }: Props) {
  const path = `${base}/records/${encodeURIComponent(id)}`;
  const record = useApi<RegisterRecord>(path);
  const trace = useApi<RegisterTrace>(`${path}/trace`);
  const done = () => { record.reload(); trace.reload(); onChanged(); };
  return (
    <Wait on={record}>{(r) => {
      const kind = model.kinds.find((k) => k.name === r.kind)!;
      return (
        <>
          <header className="mb-6">
            <p className="text-muted text-xs">{kind.label}: {kind.meaning}</p>
            <h1 className="text-xl font-semibold">{r.name}</h1>
            <p><Id>{r.id}</Id><span className="text-muted">, {words(r.status)}</span></p>
          </header>
          {record.error && <Problem>{record.error}</Problem>}
          {r.questions.length > 0 && (
            <Section title={count(r.questions.length, "open question")}>
              <ul className="space-y-4">{r.questions.map((q) => <li key={q.rule + q.what}><QuestionText q={q} /></li>)}</ul>
            </Section>
          )}
          <Section title="What the record says">
            <dl className="grid max-w-3xl gap-x-6 gap-y-2 sm:grid-cols-[12rem_1fr]">
              {kind.fields.map((f) => <Row key={f.name} label={f.label} value={shown(r.values[f.name], f.type, records)} />)}
            </dl>
          </Section>
          <Section title="Who is responsible"><Owners r={r} records={records} /></Section>
          <Section title="Connections"><Links r={r} model={model} base={base} onOpen={onOpen} onDone={done} /></Section>
          <Section title="What follows from it"><Wait on={trace}>{(t) => <Consequences t={t} start={r.name} model={model} />}</Wait></Section>
          <Section title="Change it"><Changes r={r} path={path} base={base} model={model} records={records} onDone={done} /></Section>
          <Section title="History"><History r={r} records={records} /></Section>
        </>
      );
    }}</Wait>
  );
}

function shown(value: string | boolean | null | undefined, type: string, records: RegisterRow[]): string {
  if (value === null || value === undefined) return "not on record";
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (type === "date") return day(value);
  if (type === "person") return records.find((x) => x.id === value)?.name ?? value;
  return type === "choice" ? words(value) : value;
}

function Row({ label, value }: { label: string; value: string }) {
  return <><dt className="text-muted">{label}</dt><dd className={`min-w-0 break-words ${value === "not on record" ? "text-muted italic" : ""}`}>{value}</dd></>;
}

function Owners({ r, records }: { r: RegisterRecord; records: RegisterRow[] }) {
  if (!r.roles.length) return <p className="text-muted">A person answers for themselves, so there is no owner.</p>;
  const name = (id: string) => records.find((x) => x.id === id)?.name ?? id;
  return (
    <ul className="space-y-3">{r.roles.map((role) => {
      const periods = r.owners.filter((o) => o.role === role);
      const now = periods.find((o) => o.until === null);
      return (
        <li key={role}>
          <p><span className="text-muted inline-block w-32">{words(role)} owner</span>{now ? now.name : <span className="text-danger">nobody is on record</span>}</p>
          <ul className="text-muted ml-32 text-xs">{periods.map((o) => (
            <li key={o.since}>{o.name}, {o.until ? `${day(o.since)} until ${day(o.until)}` : `since ${day(o.since)}`}: {o.reason}. {o.approved_by ? `Approved by ${name(o.approved_by)}` : "No approval on record"}</li>
          ))}</ul>
        </li>
      );
    })}</ul>
  );
}

function Links({ r, model, base, onOpen, onDone }: { r: RegisterRecord; model: GovernanceModel; base: string; onOpen: (id: string) => void; onDone: () => void }) {
  const [ending, setEnding] = useState<number>();
  const mayAct = useMayAct();
  if (!r.links.length) return <p className="text-muted">It is not connected to anything.</p>;
  const row = (l: RecordLink) => (
    <li key={l.id}>
      <div className="flex flex-wrap items-baseline gap-x-3">
        <span>{l.sentence}</span>
        <Provenance status={l.basis} />
        <button type="button" className="text-muted hover:text-text text-xs underline underline-offset-3" aria-label={`Open ${l.other_name}`} onClick={() => onOpen(l.other)}>open</button>
        {mayAct && <button type="button" className="text-muted hover:text-text text-xs underline underline-offset-3" aria-expanded={ending === l.id}
          aria-label={`End: ${l.sentence}`} onClick={() => setEnding(ending === l.id ? undefined : l.id)}>end</button>}
      </div>
      {l.note && <p className="text-muted text-xs">{l.note}</p>}
      {ending === l.id && <ReasonForm path={`${base}/links/${l.id}/end`} button="End this connection" onDone={() => { setEnding(undefined); onDone(); }} />}
    </li>
  );
  return (
    <div className="space-y-4">{model.kinds.map((k) => {
      const mine = r.links.filter((l) => l.other_kind === k.name);
      return mine.length > 0 && <div key={k.name}><h3 className="text-muted mb-1 text-xs">{k.plural}</h3><ul className="space-y-1">{mine.map(row)}</ul></div>;
    })}</div>
  );
}

function Consequences({ t, start, model }: { t: RegisterTrace; start: string; model: GovernanceModel }) {
  return (
    <div className="space-y-5">
      <p className="text-muted max-w-3xl text-xs">{t.warning}</p>
      <Reach title="If something goes wrong here, this could be affected" none="Nothing on record depends on it." items={t.could_affect} start={start} model={model} />
      <Reach title="Trouble could reach it from here" none="It rests on nothing else on record." items={t.rests_on} start={start} model={model} />
    </div>
  );
}

function Reach({ title, none, items, start, model }: { title: string; none: string; items: Affected[]; start: string; model: GovernanceModel }) {
  const [open, setOpen] = useState<string>();
  const chosen = items.find((x) => x.id === open);
  return (
    <div>
      <h3 className="mb-2 font-medium">{title}</h3>
      {!items.length && <p className="text-muted">{none}</p>}
      <dl className="grid gap-x-4 gap-y-2 sm:grid-cols-[9rem_1fr]">{model.kinds.map((k) => {
        const mine = items.filter((x) => x.kind === k.name);
        return mine.length > 0 && (
          <div key={k.name} className="contents">
            <dt className="text-muted">{k.plural}</dt>
            <dd className="flex flex-wrap gap-x-3 gap-y-1">{mine.map((x) => (
              <button key={x.id} type="button" aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? undefined : x.id)}
                className="decoration-muted underline underline-offset-3 aria-expanded:font-medium">{x.name}{!x.certain && " (rests on a guess)"}</button>
            ))}</dd>
          </div>
        );
      })}</dl>
      {chosen && (
        <div className="mt-4" role="region" aria-label={`Route to ${chosen.name}`}>
          <Chain links={[{ id: start }, ...chosen.route.map((s) => ({ id: s.name }))]}
            dash={chosen.certain ? undefined : "6 4"} color={chosen.certain ? undefined : "var(--color-inferred)"} />
          <ol className="text-muted mt-2 list-decimal pl-5 text-xs">{chosen.route.map((s) => <li key={s.id}>{s.sentence}{s.basis === "inferred" && " (a guess)"}</li>)}</ol>
        </div>
      )}
    </div>
  );
}

function Changes({ r, path, base, model, records, onDone }: { r: RegisterRecord; path: string; base: string; model: GovernanceModel; records: RegisterRow[]; onDone: () => void }) {
  const [what, setWhat] = useState("");
  const mayAct = useMayAct();
  if (!mayAct) return <ViewerNote />;
  const close = () => { setWhat(""); onDone(); };
  const choices = [["edit", "Edit the text"], ["connect", "Connect it"], ...(r.roles.length ? [["owner", "Name an owner"]] : [])];
  return (
    <>
      <div className="mb-4 flex flex-wrap gap-3">{choices.map(([key, label]) => (
        <button key={key} type="button" className="button-quiet" aria-expanded={what === key} onClick={() => setWhat(what === key ? "" : key!)}>{label}</button>
      ))}</div>
      {what === "edit" && <ChangeForm key={r.version} r={r} path={path} model={model} records={records} onDone={close} />}
      {what === "connect" && <ConnectForm r={r} base={base} model={model} records={records} onDone={close} />}
      {what === "owner" && <OwnerForm r={r} path={path} records={records} onDone={close} />}
      <p className="text-muted mt-3 max-w-2xl text-xs">{r.kind === "identity"
        ? <>Access, moving and leaving are decided under <a className="underline" href={`/access?who=${encodeURIComponent(r.id)}`}>Access Governance</a>. So the status cannot be changed here.</>
        : r.kind === "risk" ? <>Rating, treating, accepting and closing happen under <a className="underline" href={`/risk?risk=${encodeURIComponent(r.id)}`}>Technology Risk</a>. So the status cannot be changed here.</>
        : r.kind === "control" ? <>Testing, starting and retiring happen under <a className="underline" href={`/controls?control=${encodeURIComponent(r.id)}`}>Control Assurance</a>. So the status cannot be changed here.</>
        : r.kind === "evidence" ? <>Handing in and reviewing happen under <a className="underline" href="/controls">Control Assurance</a>, on the page of its control. So the status cannot be changed here.</>
        : "The status is the result of a process, such as a review or an approval. For this kind of record that process is not built yet, so it cannot be changed here."}</p>
    </>
  );
}

function History({ r, records }: { r: RegisterRecord; records: RegisterRow[] }) {
  const name = (id: string | null) => records.find((x) => x.id === id)?.name ?? id;
  const text = (v: unknown) => (v === null || v === undefined || v === "" ? "nothing" : String(v));
  return (
    <ol className="space-y-3">{r.history.map((h, i) => (
      <li key={i}>
        <p>{h.action}{h.other && <>: {name(h.record)} and {name(h.other)}</>} <span className="text-muted">by {h.by}, {moment(h.at)}</span></p>
        <p className="text-muted">{h.reason}</p>
        {h.action === "changed" && <ul className="text-muted text-xs">{Object.keys(h.after).map((k) => <li key={k}>{words(k)}: {text(h.before[k])} → {text(h.after[k])}</li>)}</ul>}
      </li>
    ))}</ol>
  );
}
