"use client";

import { useEffect, useState } from "react";
import { Step, useDesk } from "../access/acting";
import { Problem } from "../basics";
import { Ratings, Why } from "./rating";
import { post } from "@/lib/api";
import { day, words } from "@/lib/format";
import type { OpenQuestion, RiskAction, RiskRating, RiskSummary, RiskView } from "@/lib/types";

const useRisks = () => useDesk<RiskSummary>();

export function Text({ label, value, onChange, long }: { label: string; value: string; onChange: (v: string) => void; long?: boolean }) {
  return (
    <label className={long ? "block sm:col-span-2" : "block"}><span className="label">{label}</span>
      <input className="field" required maxLength={2000} value={value} onChange={(e) => onChange(e.target.value)} /></label>
  );
}

export function PersonField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  const { summary } = useRisks();
  return (
    <label><span className="label">{label}</span>
      <select className="field" required value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose a person</option>{summary.actors.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
      </select></label>
  );
}

export function NewRiskForm({ from, onDone }: { from?: OpenQuestion; onDone: (id: string) => void }) {
  const { summary } = useRisks();
  const [v, setV] = useState({ id: "risk:", name: "", category: from ? "identity-and-access" : "", cause: from?.what ?? "", event: "", impact: "", owner: "" });
  const [affects, setAffects] = useState(from?.record ?? "");
  const set = (key: keyof typeof v) => (value: string) => setV({ ...v, [key]: value });
  return (
    <Step path="" button="Register this risk" body={{ ...v, affects: [affects], ...(from && { source: `Access Governance: ${from.what}` }) }} onDone={() => onDone(v.id)}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Text label="Name" value={v.name} onChange={set("name")} />
        <label><span className="label">Id, starting with risk:</span><input className="field font-mono" required maxLength={80} value={v.id} onChange={(e) => set("id")(e.target.value)} /></label>
        <Text long label="Because of" value={v.cause} onChange={set("cause")} />
        <Text label="This could happen" value={v.event} onChange={set("event")} />
        <Text label="Which would mean" value={v.impact} onChange={set("impact")} />
        <label><span className="label">Category</span><select className="field" required value={v.category} onChange={(e) => set("category")(e.target.value)}>
          <option value="">Choose</option>{Object.keys(summary.methods[0]!.body.appetite).map((c) => <option key={c} value={c}>{words(c)}</option>)}</select></label>
        <label><span className="label">What would it affect first?</span><select className="field" required value={affects} onChange={(e) => setAffects(e.target.value)}>
          <option value="">Choose</option>{summary.targets.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
        <PersonField label="Who answers for it?" value={v.owner} onChange={set("owner")} />
      </div>
      <p className="text-muted text-xs">It starts without a rating. That does not mean that it is small.</p>
    </Step>
  );
}

const SAID: Record<string, string> = {
  effective: "Works as intended", partly: "Works with gaps", failed: "Was shown not to work", "not-shown": "Nobody has shown whether it works",
};

/** Asks the server what the present choices would give. The website never calculates a conclusion by itself. */
export function usePreview<T = RiskRating>(path: string, body: object | null) {
  const wanted = body && JSON.stringify(body);
  const [answer, setAnswer] = useState<{ of: string; rating?: T; error?: string }>();
  useEffect(() => {
    if (!wanted) return;
    let current = true;
    const timer = setTimeout(() => post<T>(path, JSON.parse(wanted)).then(
      (rating) => current && setAnswer({ of: wanted, rating }), (e: Error) => current && setAnswer({ of: wanted, error: e.message })), 200);
    return () => { current = false; clearTimeout(timer); };
  }, [path, wanted]);
  return answer?.of === wanted ? answer : undefined;
}

export function AssessForm({ x, onDone }: { x: RiskView; onDone: () => void }) {
  const { summary, base } = useRisks();
  const method = summary.methods[0]!.body, last = x.current;
  const working = x.controls.filter((c) => c.possible.length > 0);
  const level = (n: number | undefined, of: number) => (n && n <= of ? String(n) : "");
  const [scenario, setScenario] = useState(last?.scenario ?? "");
  const [likelihood, setLikelihood] = useState(() => level(last?.likelihood, method.likelihood.length));
  const [whyLikely, setWhyLikely] = useState("");
  const [impacts, setImpacts] = useState<Record<string, string>>(() => Object.fromEntries(method.areas.map((a) => [a, level(last?.impacts[a], method.impact.length)])));
  const [whyImpact, setWhyImpact] = useState("");
  const [said, setSaid] = useState<Record<string, { conclusion: string; reason: string }>>(() => Object.fromEntries(working.map((c) => [c.id, { conclusion: "not-shown", reason: "" }])));
  const complete = likelihood !== "" && Object.values(impacts).every(Boolean);
  const numbers = { likelihood: Number(likelihood), impacts: Object.fromEntries(Object.entries(impacts).map(([k, v]) => [k, Number(v)])) };
  const preview = usePreview(`${base}/${encodeURIComponent(x.id)}/preview`, complete ? { ...numbers, controls: Object.fromEntries(Object.entries(said).map(([k, v]) => [k, v.conclusion])) } : null);
  return (
    <Step path={`/${encodeURIComponent(x.id)}/assessments`} noReason button="Hand in this assessment" onDone={onDone}
      body={{ scenario, ...numbers, likelihood_reason: whyLikely, impact_reason: whyImpact, controls: said }}>
      <p className="text-muted">You judge, and the method calculates. Your judgement counts as soon as somebody else has confirmed it.</p>
      <Text label="What could happen, step by step?" value={scenario} onChange={setScenario} />
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-2 font-medium">How likely, if there were no controls?</legend>
        <label><span className="label">Likelihood</span><select className="field" required value={likelihood} onChange={(e) => setLikelihood(e.target.value)}>
          <option value="">Choose</option>{method.likelihood.map((l, i) => <option key={l.name} value={i + 1}>{i + 1}, {l.name}: {l.meaning}</option>)}</select></label>
        <Text label="Why this likelihood?" value={whyLikely} onChange={setWhyLikely} />
      </fieldset>
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-2 font-medium">How bad, if there were no controls?</legend>
        {method.areas.map((a) => (
          <label key={a}><span className="label">For {a}</span><select className="field" required value={impacts[a]} onChange={(e) => setImpacts({ ...impacts, [a]: e.target.value })}>
            <option value="">Choose</option>{method.impact.map((l, i) => <option key={l.name} value={i + 1}>{i + 1}, {l.name}: {l.meaning}</option>)}</select></label>
        ))}
        <Text long label="Why this impact?" value={whyImpact} onChange={setWhyImpact} />
      </fieldset>
      <fieldset className="space-y-4">
        <legend className="mb-2 font-medium">What does each control do today?</legend>
        {!working.length && <p>No control in operation is connected, so nothing lowers this risk.</p>}
        {working.map((c) => (
          <div key={c.id} className="grid gap-4 sm:grid-cols-2">
            <label><span className="label">{c.name}</span><select className="field" value={said[c.id]!.conclusion} onChange={(e) => setSaid({ ...said, [c.id]: { ...said[c.id]!, conclusion: e.target.value } })}>
              {c.possible.map((p) => <option key={p} value={p}>{SAID[p]}</option>)}</select>
              {!c.possible.includes("effective") && <span className="text-muted mt-1 block text-xs">Design: {c.design}. Operation: {c.operation}. So it cannot be called working.</span>}</label>
            {said[c.id]!.conclusion !== "not-shown" && <Text label={`How is that known? (${c.name})`} value={said[c.id]!.reason} onChange={(reason) => setSaid({ ...said, [c.id]: { ...said[c.id]!, reason } })} />}
          </div>
        ))}
      </fieldset>
      <div className="bg-panel border-line rounded border p-4" aria-live="polite">
        <p className="mb-2 font-medium">What the method makes of it</p>
        {!complete && <p className="text-muted">Choose the likelihood and every impact first.</p>}
        {complete && !preview && <p className="text-muted">Calculating…</p>}
        {preview?.error && <Problem>{preview.error}</Problem>}
        {preview?.rating && <div className="space-y-3"><Ratings r={preview.rating} limit={x.appetite} /><Why lines={preview.rating.why} /></div>}
      </div>
    </Step>
  );
}

const KINDS: [string, string][] = [
  ["reduce", "Reduce it: do something that lowers it"], ["avoid", "Avoid it: stop what causes it"],
  ["transfer", "Transfer it: let somebody else carry the loss"], ["accept", "Accept it: live with it for a limited time"],
];

const plus = (from: string, days: number) => new Date(Date.parse(from) + days * 86_400_000).toISOString().slice(0, 10);

export function TreatForm({ x, onDone }: { x: RiskView; onDone: () => void }) {
  const { summary } = useRisks();
  const today = summary.organisation.today, rule = summary.methods[0]!.body.accept[x.residual!];
  const [kind, setKind] = useState("reduce");
  const [plan, setPlan] = useState("");
  const [until, setUntil] = useState("");
  const [actions, setActions] = useState([{ what: "", owner: "", due: "" }]);
  const set = (i: number, more: object) => setActions(actions.map((a, n) => (n === i ? { ...a, ...more } : a)));
  const accept = kind === "accept";
  const may = rule?.by.map((d) => (d === "risk-owner" ? "the risk owner" : d)).join(" or ");
  return (
    <Step path={`/${encodeURIComponent(x.id)}/treatments`} noReason button="Propose this" onDone={onDone}
      body={{ kind, plan, ...(accept ? { until } : { actions }) }}>
      <div className="grid gap-4 sm:grid-cols-2">
        <label><span className="label">What should be done?</span><select className="field" value={kind} onChange={(e) => setKind(e.target.value)}>
          {KINDS.map(([k, label]) => <option key={k} value={k}>{label}</option>)}</select></label>
        <Text label={accept ? "Why is it acceptable for now?" : "What is the idea, and why should it help?"} value={plan} onChange={setPlan} />
        {accept && <label><span className="label">Until, at the latest</span><input className="field" type="date" required min={plus(today, 1)} max={plus(today, rule?.days ?? 0)} value={until} onChange={(e) => setUntil(e.target.value)} /></label>}
      </div>
      {accept && <p>{may ? `A risk rated ${x.residual} can be accepted by ${may}, for ${rule!.days} days at most.` : `Nobody may accept a risk rated ${x.residual}.`} It stays as big as it is, stays in the list, and the acceptance ends by itself.</p>}
      {!accept && <>
        {actions.map((a, i) => (
          <fieldset key={i} className="grid gap-4 sm:grid-cols-[2fr_1fr_1fr]">
            <legend className="mb-1 font-medium">Step {i + 1}</legend>
            <Text label="What" value={a.what} onChange={(what) => set(i, { what })} />
            <PersonField label="Who" value={a.owner} onChange={(owner) => set(i, { owner })} />
            <label><span className="label">Until</span><input className="field" type="date" required min={today} value={a.due} onChange={(e) => set(i, { due: e.target.value })} /></label>
          </fieldset>
        ))}
        <div className="flex gap-3">
          <button type="button" className="button-quiet" disabled={actions.length >= 20} onClick={() => setActions([...actions, { what: "", owner: "", due: "" }])}>Add a step</button>
          {actions.length > 1 && <button type="button" className="button-quiet" onClick={() => setActions(actions.slice(0, -1))}>Remove the last one</button>}
        </div>
      </>}
    </Step>
  );
}

export function DoneForm({ x, a, onDone }: { x: RiskView; a: RiskAction; onDone: () => void }) {
  const [evidence, setEvidence] = useState("");
  return (
    <Step path={`/actions/${a.id}/done`} button="Say that it is done" body={{ evidence: evidence || null }} onDone={onDone}>
      <p className="text-muted">Possible for {a.able.map((p) => p.name).join(", ")}. It was due on {day(a.due)}. The rating stays as it is until the risk is assessed again.</p>
      <label className="block max-w-md"><span className="label">Evidence on record (optional)</span><select className="field" value={evidence} onChange={(e) => setEvidence(e.target.value)}>
        <option value="">None</option>{x.evidence.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></label>
    </Step>
  );
}
