"use client";

import { createContext, useContext, type ReactNode } from "react";
import { useMayAct } from "../account";
import { Form } from "../register/forms";
import type { AccessSummary } from "@/lib/types";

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
