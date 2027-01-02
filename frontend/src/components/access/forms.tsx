"use client";

import { useState } from "react";
import { Step, useDesk } from "./acting";
import type { AccessView } from "@/lib/types";

/** Ask for a role or a single permission. What does not fit the type or department is refused by the server, with the reason. */
export function AskForm({ x }: { x: AccessView }) {
  const { summary } = useDesk();
  const [what, setWhat] = useState("");
  const [basis, setBasis] = useState("standing");
  const [until, setUntil] = useState("");
  const single = what.startsWith("app:");
  const person = ["employee", "contractor", "third-party"].includes(x.type);
  const kind = basis === "emergency" && !(single && person) ? "standing" : basis;
  return (
    <Step path="/requests" button={kind === "emergency" ? "Start it now" : "Send the request"}
      body={{ identity: x.id, basis: kind, ...(single ? { permission: what } : { role: what }), ...(kind === "temporary" && { last_day: until }) }}>
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="label">What is needed?</span>
          <select className="field" required value={what} onChange={(e) => setWhat(e.target.value)}>
            <option value="">Choose</option>
            <optgroup label="Roles">{summary.roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</optgroup>
            <optgroup label="Single permissions">{summary.permissions.map((p) => <option key={p.id} value={p.id}>{p.label} ({p.application}){p.privileged && ", far-reaching"}</option>)}</optgroup>
          </select></label>
        <label><span className="label">For how long?</span>
          <select className="field" value={kind} onChange={(e) => setBasis(e.target.value)}>
            <option value="standing">Until it is ended</option>
            <option value="temporary">For a limited time</option>
            {single && person && <option value="emergency">Emergency: now, and judged afterwards</option>}
          </select></label>
        {kind === "temporary" && <label><span className="label">Last day</span><input className="field" type="date" required min={summary.organisation.today} value={until} onChange={(e) => setUntil(e.target.value)} /></label>}
      </div>
      {kind === "emergency" && <p>It starts without an approval and ends after {String(summary.policy.emergency_days)} day. Within {String(summary.policy.emergency_review_days)} days, others decide whether it was justified.</p>}
    </Step>
  );
}

/** Somebody new: registered at once, but without any access until the role is approved. */
export function JoinForm({ onDone }: { onDone: (id: string) => void }) {
  const { summary } = useDesk();
  const [v, setV] = useState({ id: "human:", name: "", type: "employee", purpose: "", manager: "", role: "" });
  const set = (key: keyof typeof v) => (e: { target: { value: string } }) => setV({ ...v, [key]: e.target.value });
  return (
    <Step path="/joiners" button="Register and ask for the access" body={v} onDone={() => onDone(v.id)}>
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="label">Name</span><input className="field" required maxLength={120} value={v.name} onChange={set("name")} /></label>
        <label><span className="label">Id, starting with human:</span><input className="field font-mono" required maxLength={80} value={v.id} onChange={set("id")} /></label>
        <label><span className="label">Type</span><select className="field" value={v.type} onChange={set("type")}>
          <option value="employee">employee</option><option value="contractor">contractor</option></select></label>
        <label><span className="label">Job</span><select className="field" required value={v.role} onChange={set("role")}>
          <option value="">Choose</option>{summary.roles.map((r) => <option key={r.id} value={r.id}>{r.name}{r.department && `, ${r.department}`}</option>)}</select></label>
        <label><span className="label">Line manager</span><select className="field" required value={v.manager} onChange={set("manager")}>
          <option value="">Choose a person</option>{summary.actors.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
        <label><span className="label">What will this person do?</span><input className="field" required maxLength={2000} value={v.purpose} onChange={set("purpose")} /></label>
      </div>
    </Step>
  );
}

export function NewReviewForm({ onDone }: { onDone: () => void }) {
  const [name, setName] = useState("");
  const [scope, setScope] = useState("privileged");
  const [due, setDue] = useState("");
  return (
    <Step path="/reviews" button="Start the review" noReason body={{ name, scope, due }} onDone={onDone}>
      <div className="grid gap-4 sm:grid-cols-3">
        <label><span className="label">Name</span><input className="field" required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label><span className="label">Which access?</span><select className="field" value={scope} onChange={(e) => setScope(e.target.value)}>
          <option value="privileged">Only far-reaching access</option><option value="all">All access</option></select></label>
        <label><span className="label">Due on</span><input className="field" type="date" required value={due} onChange={(e) => setDue(e.target.value)} /></label>
      </div>
    </Step>
  );
}
