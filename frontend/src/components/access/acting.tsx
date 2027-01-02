"use client";

import { createContext, useContext, useState, type ReactNode } from "react";
import { useMayAct } from "../account";
import { Section } from "../basics";
import { Form } from "../register/forms";
import { moment } from "@/lib/format";
import type { AccessSummary, Named, RegisterRecord } from "@/lib/types";

/** What every screen with decisions by people knows. Each screen adds its own part. */
type People = Pick<AccessSummary, "organisation" | "acting_as" | "may_choose" | "actors">;

export interface Desk<S extends People = AccessSummary> {
  base: string;
  summary: S;
  person: string; // as whom this login acts; empty until somebody is chosen
  choose: (id: string) => void;
  changed: () => void;
}

const Context = createContext<Desk<People> | undefined>(undefined);
export const DeskProvider = Context.Provider;
export const useDesk = <S extends People = AccessSummary>() => useContext(Context) as Desk<S>;

/** In the fictional bank one may play anybody, to try both sides of an approval. In a real one a login is one person. */
export function ActingAs() {
  const { summary, person, choose } = useDesk<People>();
  const mayAct = useMayAct();
  if (!mayAct) return null;
  if (!summary.may_choose) {
    const me = summary.actors.find((a) => a.id === summary.acting_as);
    return <p className="text-muted text-xs">{me ? `You act as ${me.name}.` : "Your login is not connected to a person here, so you can only look."}</p>;
  }
  return (
    <div className="bg-panel border-line max-w-3xl rounded border p-3">
      <label className="block"><span className="label">You act as</span>
        <select className="field max-w-md" value={person} onChange={(e) => choose(e.target.value)}>
          <option value="">Choose a person of the bank</option>
          {summary.actors.map((a) => <option key={a.id} value={a.id}>{a.name}, {a.department}</option>)}
        </select></label>
      <p className="text-muted mt-2 text-xs">The bank is fictional, so you can play everybody and try both sides of an approval. The history keeps your login and the person.</p>
    </div>
  );
}

/** Every step here needs somebody who takes it, and a reason. */
export function Step({ path, body, button, onDone, children, noReason }: { path: string; body?: object; button: string; onDone?: () => void; children?: ReactNode; noReason?: boolean }) {
  const { base, person, changed } = useDesk();
  return (
    <Form path={base + path} button={button} ready={person !== ""} noReason={noReason} body={() => ({ ...body, acting: person })} onDone={() => { changed(); onDone?.(); }}>
      {children}
      {person === "" && <p className="text-muted">Choose at the top as whom you act.</p>}
    </Form>
  );
}

export const names = (people: Named[]) => people.map((p) => p.name).join(" or ") || "nobody at the moment";

/** Yes or no by somebody who may say it, always with a reason. */
export function Decide({ path, yes, no, able, about }: { path: string; yes: string; no: string; able: Named[]; about: string }) {
  const [what, setWhat] = useState("");
  const { person, summary } = useDesk<People>();
  const me = summary.actors.find((a) => a.id === person)?.name;
  return (
    <div className="mt-3">
      <p>{able.length ? `Can be decided by ${names(able)}.` : <span className="text-danger">Nobody is left who may decide this.</span>}</p>
      <div className="mt-2 flex flex-wrap gap-3">{[["yes", yes], ["no", no]].map(([key, label]) => (
        <button key={key} type="button" className="button-quiet" aria-expanded={what === key} aria-label={`${label}: ${about}`} onClick={() => setWhat(what === key ? "" : key!)}>{label}</button>
      ))}</div>
      {what && (
        <Step key={what} path={path} body={{ agree: what === "yes" }} button={what === "yes" ? `${yes} it` : `${no} it`} onDone={() => setWhat("")}>
          {me && !able.some((p) => p.id === person) && <p className="text-muted">{me} may not decide this, so the server will refuse.</p>}
        </Step>
      )}
    </div>
  );
}

/** What happened to a record, with the person somebody acted as and the login that did it. */
export function Past({ entries }: { entries: RegisterRecord["history"] }) {
  const { summary } = useDesk<People>();
  return (
    <Section title="History">
      <ol className="max-w-3xl space-y-2">{entries.map((h, i) => (
        <li key={i}>{h.action} <span className="text-muted">by {typeof h.after.person === "string" ? `${summary.actors.find((a) => a.id === h.after.person)?.name ?? h.after.person}, login ${h.by}` : h.by}, {moment(h.at)}. {h.reason}</span></li>
      ))}</ol>
    </Section>
  );
}
