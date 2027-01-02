"use client";

import { useState, type ReactNode } from "react";
import { Step, useDesk } from "../access/acting";
import { Problem } from "../basics";
import { PersonField, Text, usePreview } from "../risk/forms";
import { words } from "@/lib/format";
import type { Conclusion, ControlEvidence, ControlSummary, ControlTest, ControlView } from "@/lib/types";

const useControls = () => useDesk<ControlSummary>();
const at = (id: string) => encodeURIComponent(id);

function Day({ label, value, onChange, min, max }: { label: string; value: string; onChange: (v: string) => void; min?: string; max?: string }) {
  return <label><span className="label">{label}</span><input className="field" type="date" required min={min} max={max} value={value} onChange={(e) => onChange(e.target.value)} /></label>;
}

function Choice({ label, value, onChange, options }: { label: string; value: string; onChange: (v: string) => void; options: [string, string][] }) {
  return (
    <label><span className="label">{label}</span><select className="field" required value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">Choose</option>{options.map(([k, text]) => <option key={k} value={k}>{text}</option>)}</select></label>
  );
}

/** One conclusion: the words, the reasons, and what would change it. */
export function Concluded({ c }: { c: Conclusion }) {
  return (
    <>
      <p className={`font-medium ${c.code === "failed" || c.code === "inadequate" ? "text-danger" : ""}`}>{c.says[0]!.toUpperCase() + c.says.slice(1)}</p>
      <ul className="mt-1 space-y-1">{c.why.map((w) => <li key={w}>{w}</li>)}</ul>
      {c.next && <p className="mt-1"><span className="text-muted">Next: </span>{c.next}</p>}
    </>
  );
}

/** What the server would conclude from this test. Shown before anything is stored. */
function Outcome({ path, body }: { path: string; body: object | null }) {
  const preview = usePreview<Conclusion>(path, body);
  return (
    <div className="bg-panel border-line rounded border p-4" aria-live="polite">
      <p className="text-muted mb-2">What this test would say, if somebody confirms it</p>
      {!body && <p>Fill in the rest first.</p>}
      {body && !preview && <p>Calculating…</p>}
      {preview?.error && <Problem>{preview.error}</Problem>}
      {preview?.rating && <Concluded c={preview.rating} />}
    </div>
  );
}

const CHECK = { procedure: "x", finding: "x" }; // the preview needs no words, only answers and numbers

function How({ way, setWay, procedure, setProcedure, finding, setFinding, children }: {
  way: string; setWay: (v: string) => void; procedure: string; setProcedure: (v: string) => void; finding: string; setFinding: (v: string) => void; children: ReactNode;
}) {
  const { summary } = useControls();
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2">
        <Choice label="How did you test it?" value={way} onChange={setWay} options={Object.entries(summary.standard.ways).map(([k, text]) => [k, `${words(k)}: ${text}`])} />
        <Text label="What exactly did you do?" value={procedure} onChange={setProcedure} />
      </div>
      {children}
      <Text label="What did you find?" value={finding} onChange={setFinding} />
    </>
  );
}

export function DesignForm({ x, onDone }: { x: ControlView; onDone: () => void }) {
  const { summary, base } = useControls();
  const questions = Object.entries(summary.standard.questions);
  const [way, setWay] = useState(""), [procedure, setProcedure] = useState(""), [finding, setFinding] = useState("");
  const [said, setSaid] = useState<Record<string, { answer: string; reason: string }>>(() => Object.fromEntries(questions.map(([k]) => [k, { answer: "", reason: "" }])));
  const body = { aspect: "design", way, answers: said };
  const ready = way !== "" && Object.values(said).every((a) => a.answer !== "");
  const checked = Object.fromEntries(Object.entries(said).map(([k, a]) => [k, { answer: a.answer, reason: a.reason || "no reason yet" }]));
  return (
    <Step path={`/${at(x.id)}/tests`} noReason button="Hand in this test" body={{ ...body, procedure, finding }} onDone={onDone}>
      <p className="text-muted">Would this control help at all, if it were done every time? Whether it is really done is the other question.</p>
      <How {...{ way, setWay, procedure, setProcedure, finding, setFinding }}>
        {questions.map(([k, question]) => (
          <div key={k} className="grid gap-4 sm:grid-cols-[1fr_1fr]">
            <Choice label={question} value={said[k]!.answer} onChange={(answer) => setSaid({ ...said, [k]: { ...said[k]!, answer } })} options={[["yes", "Yes"], ["no", "No"], ["unknown", "Nobody knows"]]} />
            <Text label="How do you know?" value={said[k]!.reason} onChange={(reason) => setSaid({ ...said, [k]: { ...said[k]!, reason } })} />
          </div>
        ))}
      </How>
      <Outcome path={`${base}/${at(x.id)}/tests/preview`} body={ready ? { ...body, answers: checked, ...CHECK } : null} />
    </Step>
  );
}

export function OperationForm({ x, onDone }: { x: ControlView; onDone: () => void }) {
  const { summary, base } = useControls();
  const [way, setWay] = useState(""), [procedure, setProcedure] = useState(""), [finding, setFinding] = useState("");
  const [period, setPeriod] = useState({ period_start: "", period_end: "" });
  const [n, setN] = useState({ population: "", passed: "", failed: "0", unknown: "0" });
  const [evidence, setEvidence] = useState<string[]>([]);
  const number = (key: keyof typeof n, label: string) => (
    <label><span className="label">{label}</span><input className="field" type="number" required min={0} step={1} value={n[key]} onChange={(e) => setN({ ...n, [key]: e.target.value })} /></label>
  );
  const ready = way !== "" && period.period_start !== "" && period.period_end !== "" && Object.values(n).every((v) => v !== "");
  const body = { aspect: "operation", way, ...period, ...Object.fromEntries(Object.entries(n).map(([k, v]) => [k, Number(v)])), evidence };
  const today = summary.organisation.today;
  return (
    <Step path={`/${at(x.id)}/tests`} noReason button="Hand in this test" body={{ ...body, procedure, finding }} onDone={onDone}>
      <p className="text-muted">Was it really done? Count cases from a period that is over. A case without proof is neither a success nor a failure.</p>
      <How {...{ way, setWay, procedure, setProcedure, finding, setFinding }}>
        <div className="grid gap-4 sm:grid-cols-3">
          <Day label="Period from" value={period.period_start} max={today} onChange={(v) => setPeriod({ ...period, period_start: v })} />
          <Day label="Period to" value={period.period_end} min={period.period_start} max={today} onChange={(v) => setPeriod({ ...period, period_end: v })} />
          {number("population", "How many cases were there?")}
          {number("passed", "Looked at, as intended")}{number("failed", "Looked at, went wrong")}{number("unknown", "Looked at, without proof")}
        </div>
        <fieldset><legend className="label">Which evidence did you use?</legend>
          {!x.evidence.length && <p className="text-muted">None is connected to this control. Ask for some first.</p>}
          {x.evidence.map((e) => (
            <label key={e.id} className="flex items-center gap-2 py-0.5"><input type="checkbox" checked={evidence.includes(e.id)} onChange={(c) => setEvidence(c.target.checked ? [...evidence, e.id] : evidence.filter((i) => i !== e.id))} />{e.name} <span className="text-muted">({words(e.status)})</span></label>
          ))}
        </fieldset>
      </How>
      <Outcome path={`${base}/${at(x.id)}/tests/preview`} body={ready ? { ...body, ...CHECK } : null} />
    </Step>
  );
}

export function AskForm({ x, onDone }: { x: ControlView; onDone: () => void }) {
  const today = useControls().summary.organisation.today;
  const [v, setV] = useState({ id: "evidence:", name: "", description: x.evidence_needed, period_start: "", period_end: "", due: "", owner: "" });
  const set = (key: keyof typeof v) => (value: string) => setV({ ...v, [key]: value });
  return (
    <Step path={`/${at(x.id)}/evidence`} button="Ask for it" body={v} onDone={onDone}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Text label="Name" value={v.name} onChange={set("name")} />
        <label><span className="label">Id, starting with evidence:</span><input className="field font-mono" required maxLength={80} value={v.id} onChange={(e) => set("id")(e.target.value)} /></label>
        <Text long label="What should it show?" value={v.description} onChange={set("description")} />
        <Day label="Period from" value={v.period_start} max={today} onChange={set("period_start")} />
        <Day label="Period to" value={v.period_end} min={v.period_start} onChange={set("period_end")} />
        <PersonField label="Who should provide it?" value={v.owner} onChange={set("owner")} />
        <Day label="Until when?" value={v.due} min={today} onChange={set("due")} />
      </div>
    </Step>
  );
}

/** The content as base64, because every request of this website is JSON. */
const read = (file: File) => new Promise<string>((done, fail) => {
  const reader = new FileReader();
  reader.onload = () => done(String(reader.result).split(",")[1] ?? "");
  reader.onerror = () => fail(reader.error);
  reader.readAsDataURL(file);
});

export function SubmitForm({ e, onDone }: { e: ControlEvidence; onDone: () => void }) {
  const { largest_file: largest, file_types: types } = useControls().summary.standard;
  const [content, setContent] = useState(""), [reference, setReference] = useState("");
  const [file, setFile] = useState<{ file_name: string; file: string }>();
  const [problem, setProblem] = useState("");
  async function choose(chosen: File | undefined) {
    setFile(undefined); setProblem("");
    if (!chosen) return;
    if (chosen.size > largest) return setProblem(`This file is larger than ${largest / 1000} kB. Say where it is instead.`);
    try { setFile({ file_name: chosen.name, file: await read(chosen) }); } catch { setProblem("This file cannot be read."); }
  }
  return (
    <Step path={`/evidence/${at(e.id)}/submissions`} noReason button="Hand it in" onDone={onDone} body={{ content, reference: reference || null, ...file }}>
      <p className="text-muted">Use fictional content only. It counts after somebody else has accepted it.</p>
      <Text label="What does it contain?" value={content} onChange={setContent} />
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="label">A file ({types.join(", ")}, {largest / 1000} kB at most)</span><input className="field" type="file" accept={types.map((t) => `.${t}`).join(",")} onChange={(c) => choose(c.target.files?.[0])} /></label>
        <label><span className="label">Or where the original is</span><input className="field" required={!file} maxLength={2000} value={reference} onChange={(c) => setReference(c.target.value)} /></label>
      </div>
      {problem && <Problem>{problem}</Problem>}
    </Step>
  );
}

const OUTCOMES: [string, string][] = [["accepted", "Accept it: complete and about the right period"], ["incomplete", "Return it: something is missing"], ["rejected", "Reject it: it does not show this"]];

export function ReviewForm({ e, onDone }: { e: ControlEvidence; onDone: () => void }) {
  const today = useControls().summary.organisation.today;
  const [outcome, setOutcome] = useState(""), [until, setUntil] = useState("");
  return (
    <Step path={`/evidence/${at(e.id)}/decision`} button="Decide this" onDone={onDone} body={{ outcome, ...(outcome === "accepted" && { valid_until: until }) }}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Choice label="What do you decide?" value={outcome} onChange={setOutcome} options={OUTCOMES} />
        {outcome === "accepted" && <Day label="It counts until" value={until} min={today} onChange={setUntil} />}
      </div>
    </Step>
  );
}

export function IssueForm({ t, onDone }: { t: ControlTest; onDone: () => void }) {
  const today = useControls().summary.organisation.today;
  const [v, setV] = useState({ name: "", description: t.finding, severity: "", owner: "", due: "" });
  const set = (key: keyof typeof v) => (value: string) => setV({ ...v, [key]: value });
  return (
    <Step path={`/tests/${t.id}/issue`} button="Raise this issue" body={v} onDone={onDone}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Text label="Short name" value={v.name} onChange={set("name")} />
        <Choice label="How serious is it?" value={v.severity} onChange={set("severity")} options={["low", "medium", "high", "critical"].map((l) => [l, l])} />
        <Text long label="What is wrong?" value={v.description} onChange={set("description")} />
        <PersonField label="Who puts it right?" value={v.owner} onChange={set("owner")} />
        <Day label="Until when?" value={v.due} min={today} onChange={set("due")} />
      </div>
    </Step>
  );
}

export function NewControlForm({ onDone }: { onDone: (id: string) => void }) {
  const { summary: s } = useControls();
  const [v, setV] = useState({ id: "control:", name: "", objective: "", nature: "", frequency: "", evidence_needed: "", scope: "", testing: "", owner: "" });
  const [risk, setRisk] = useState(""), [application, setApplication] = useState("");
  const set = (key: keyof typeof v) => (value: string) => setV({ ...v, [key]: value });
  const body = { ...v, scope: v.scope || null, testing: v.testing || null, risks: [risk], applications: application ? [application] : [] };
  return (
    <Step path="" button="Add this control" body={body} onDone={() => onDone(v.id)}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Text label="Name" value={v.name} onChange={set("name")} />
        <label><span className="label">Id, starting with control:</span><input className="field font-mono" required maxLength={80} value={v.id} onChange={(e) => set("id")(e.target.value)} /></label>
        <Text long label="What should it achieve?" value={v.objective} onChange={set("objective")} />
        <Choice label="Which risk should it reduce?" value={risk} onChange={setRisk} options={s.risks.map((r) => [r.id, r.name])} />
        <label><span className="label">For which application? (optional)</span><select className="field" value={application} onChange={(e) => setApplication(e.target.value)}>
          <option value="">None in particular</option>{s.applications.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
        <Choice label="When does it act?" value={v.nature} onChange={set("nature")} options={[["preventive", "Before: it prevents"], ["detective", "After: it notices"], ["corrective", "After: it repairs"]]} />
        <Choice label="How often is it done?" value={v.frequency} onChange={set("frequency")} options={Object.keys(s.standard.sample).map((f) => [f, words(f)])} />
        <Text label="What would show that it works?" value={v.evidence_needed} onChange={set("evidence_needed")} />
        <PersonField label="Who answers for it?" value={v.owner} onChange={set("owner")} />
        <label><span className="label">What is it done for? (optional)</span><input className="field" maxLength={2000} value={v.scope} onChange={(e) => set("scope")(e.target.value)} /></label>
        <label><span className="label">How is it tested? (optional)</span><input className="field" maxLength={2000} value={v.testing} onChange={(e) => set("testing")(e.target.value)} /></label>
      </div>
      <p className="text-muted text-xs">It starts as planned. It lowers no risk before its design and its operation were tested.</p>
    </Step>
  );
}
