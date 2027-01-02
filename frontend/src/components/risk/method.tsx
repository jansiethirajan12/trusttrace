"use client";

import { useState } from "react";
import { useDesk } from "../access/acting";
import { useAccount } from "../account";
import { Section } from "../basics";
import { Form } from "../register/forms";
import { Matrix } from "./rating";
import { day, words } from "@/lib/format";
import type { RiskLevel, RiskMethod, RiskMethodBody, RiskSummary } from "@/lib/types";

const who = (by: string[]) => by.map((d) => (d === "risk-owner" ? "the risk owner" : d)).join(" or ");

/** How ratings come about, for everybody to read. Only an administrator can write a new version. */
export function MethodSection() {
  const { summary } = useDesk<RiskSummary>();
  const [version, setVersion] = useState<number>();
  const [editing, setEditing] = useState(false);
  const isAdmin = useAccount()?.role === "admin";
  const newest = summary.methods[0];
  if (!newest) return null;
  const m = summary.methods.find((x) => x.version === version) ?? newest;
  return (
    <Section title="The method behind the ratings">
      <p className="text-muted mb-3 max-w-3xl">An example for a fictional bank, not a standard and not the method of a real bank. Old ratings keep the version they were made with.</p>
      {summary.methods.length > 1 && (
        <label className="mb-4 block max-w-md"><span className="label">Version</span><select className="field" value={m.version} onChange={(e) => setVersion(Number(e.target.value))}>
          {summary.methods.map((x) => <option key={x.version} value={x.version}>{x.version}, from {day(x.made_on)}{x === newest && " (applies now)"}</option>)}</select></label>
      )}
      <p className="text-muted mb-4 text-xs">Written by {m.made_by}: {m.reason}</p>
      <Shown m={m} />
      <div className="mt-5">
        {isAdmin ? <button type="button" className="button-quiet" aria-expanded={editing} onClick={() => setEditing(!editing)}>Write a new version</button>
          : <p className="text-muted text-xs">Only an administrator can write a new version.</p>}
        {isAdmin && editing && <Editor key={newest.version} newest={newest} onDone={() => { setEditing(false); setVersion(undefined); }} />}
      </div>
    </Section>
  );
}

function Shown({ m }: { m: RiskMethod }) {
  const b = m.body;
  return (
    <div className="space-y-5">
      <Matrix m={m} />
      <ul className="max-w-3xl list-disc space-y-1 pl-5">
        <li>Harm is judged for {b.areas.join(", ")}. The highest judgement decides.</li>
        <li>A control that works lowers the risk by {b.lowers.effective}, one that works with gaps by {b.lowers.partly}. One that failed, or that nobody has shown to work, lowers nothing.</li>
        <li>{Object.entries(b.axis).map(([nature, axis]) => `${nature} controls lower the ${axis}`).join(", ")}.</li>
        <li>{b.combine === "sum" ? "Several controls add up" : "Of several controls on the same side, the strongest counts"}, and {b.most} levels are the most they can do.</li>
        <li>What waits for a decision goes to {b.escalate_to} after {b.ratings.map((r) => `${b.escalate_days[r]} days if ${r}`).join(", ")}.</li>
        <li>A rating is looked at again after {b.ratings.map((r) => `${b.review_days[r]} days if ${r}`).join(", ")}.</li>
        {b.ratings.map((r) => <li key={r}>{b.accept[r]!.by.length ? `A risk rated ${r} can be accepted by ${who(b.accept[r]!.by)}, for ${b.accept[r]!.days} days at most.` : `Nobody may accept a risk rated ${r}.`}</li>)}
      </ul>
      <details className="max-w-3xl"><summary className="cursor-pointer">What the levels mean, and the limit for each category</summary>
        <div className="mt-3 grid gap-6 sm:grid-cols-2">
          {(["likelihood", "impact"] as const).map((axis) => (
            <div key={axis}><h3 className="mb-1 font-medium">{axis === "likelihood" ? "Likelihood" : "Impact"}</h3>
              <ol className="list-decimal pl-5">{b[axis].map((l) => <li key={l.name}>{l.name}: <span className="text-muted">{l.meaning}</span></li>)}</ol></div>
          ))}
          <div><h3 className="mb-1 font-medium">Limits</h3>
            <ul>{Object.entries(b.appetite).map(([c, r]) => <li key={c}>{words(c)}: {r}</li>)}</ul></div>
        </div>
      </details>
    </div>
  );
}

function Editor({ newest, onDone }: { newest: RiskMethod; onDone: () => void }) {
  const { base, summary, changed } = useDesk<RiskSummary>();
  const [b, setB] = useState<RiskMethodBody>(newest.body);
  const set = (more: Partial<RiskMethodBody>) => setB({ ...b, ...more });
  const departments = [...new Set(summary.actors.map((a) => a.department).filter((d) => d !== null))].sort();
  const level = (axis: "likelihood" | "impact", i: number, more: Partial<RiskLevel>) => set({ [axis]: b[axis].map((l, n) => (n === i ? { ...l, ...more } : l)) });
  /** A new highest level starts with the ratings of the one below it, so the matrix always stays complete. */
  const grow = (axis: "likelihood" | "impact") => set({
    [axis]: [...b[axis], { name: "", meaning: "" }],
    matrix: axis === "likelihood" ? [...b.matrix, b.matrix.at(-1)!] : b.matrix.map((row) => [...row, row.at(-1)!]),
  });
  const shrink = (axis: "likelihood" | "impact") => set({
    [axis]: b[axis].slice(0, -1), matrix: axis === "likelihood" ? b.matrix.slice(0, -1) : b.matrix.map((row) => row.slice(0, -1)),
  });
  const pick = (label: string, value: string, options: string[], onChange: (v: string) => void, hidden?: boolean) => (
    <label><span className={hidden ? "sr-only" : "label"}>{label}</span><select className="field" value={value} onChange={(e) => onChange(e.target.value)}>{options.map((o) => <option key={o} value={o}>{words(o)}</option>)}</select></label>
  );
  const number = (label: string, value: number, min: number, max: number, onChange: (v: number) => void) => (
    <label><span className="label">{label}</span><input className="field" type="number" required min={min} max={max} value={value} onChange={(e) => onChange(Number(e.target.value))} /></label>
  );
  return (
    <Form path={`${base}/method/versions`} button={`Publish version ${newest.version + 1}`} onDone={() => { changed(); onDone(); }} body={() => ({ based_on: newest.version, body: b })}>
      <p className="text-muted">Old ratings stay as they are, and are marked as out of date until somebody judges the risk again.</p>
      {(["likelihood", "impact"] as const).map((axis) => (
        <fieldset key={axis} className="space-y-2">
          <legend className="mb-2 font-medium">Levels of {axis}, from the lowest to the highest</legend>
          {b[axis].map((l, i) => (
            <div key={i} className="grid gap-2 sm:grid-cols-[10rem_1fr]">
              <input className="field" required maxLength={60} aria-label={`Name of ${axis} ${i + 1}`} value={l.name} onChange={(e) => level(axis, i, { name: e.target.value })} />
              <input className="field" required maxLength={200} aria-label={`Meaning of ${axis} ${i + 1}`} value={l.meaning} onChange={(e) => level(axis, i, { meaning: e.target.value })} />
            </div>
          ))}
          <div className="flex gap-3">
            <button type="button" className="button-quiet" disabled={b[axis].length >= 7} onClick={() => grow(axis)}>Add a higher {axis}</button>
            <button type="button" className="button-quiet" disabled={b[axis].length <= 3} onClick={() => shrink(axis)}>Remove the highest {axis}</button>
          </div>
        </fieldset>
      ))}
      <fieldset>
        <legend className="mb-2 font-medium">Matrix</legend>
        <div className="overflow-x-auto"><table className="text-xs"><tbody>
          {b.likelihood.map((l, i) => i).reverse().map((i) => (
            <tr key={i}><th scope="row" className="text-muted pr-2 text-right font-normal">{b.likelihood[i]!.name}</th>
              {b.impact.map((_, j) => <td key={j} className="min-w-28 p-0.5">{pick(`Rating for likelihood ${i + 1}, impact ${j + 1}`, b.matrix[i]![j]!, b.ratings,
                (v) => set({ matrix: b.matrix.map((row, r) => (r === i ? row.map((x, c) => (c === j ? v : x)) : row)) }), true)}</td>)}</tr>
          ))}
          <tr><td />{b.impact.map((x, j) => <td key={j} className="text-muted text-center">{x.name}</td>)}</tr>
        </tbody></table></div>
      </fieldset>
      <fieldset className="grid gap-4 sm:grid-cols-3">
        <legend className="mb-2 font-medium">What controls can do</legend>
        {number("Works as intended lowers by", b.lowers.effective, 0, 6, (effective) => set({ lowers: { ...b.lowers, effective } }))}
        {number("Works with gaps lowers by", b.lowers.partly, 0, 6, (partly) => set({ lowers: { ...b.lowers, partly } }))}
        {number("All together at most", b.most, 1, 6, (most) => set({ most }))}
        {pick("Several controls", b.combine, ["strongest", "sum"], (combine) => set({ combine }))}
        {Object.entries(b.axis).map(([nature, axis]) => <div key={nature}>{pick(`${nature} controls lower`, axis, ["likelihood", "impact"], (v) => set({ axis: { ...b.axis, [nature]: v } }))}</div>)}
      </fieldset>
      <fieldset className="grid gap-4 sm:grid-cols-3">
        <legend className="mb-2 font-medium">Limit for each category</legend>
        {Object.entries(b.appetite).map(([c, r]) => <div key={c}>{pick(words(c), r, b.ratings, (v) => set({ appetite: { ...b.appetite, [c]: v } }))}</div>)}
      </fieldset>
      <fieldset className="space-y-4">
        <legend className="mb-2 font-medium">Dates and people for each rating</legend>
        {b.ratings.map((r) => (
          <fieldset key={r} className="grid gap-4 sm:grid-cols-4">
            <legend className="text-muted mb-1">If rated {r}</legend>
            {number("Look again after days", b.review_days[r]!, 1, 1000, (v) => set({ review_days: { ...b.review_days, [r]: v } }))}
            {number("Escalate after days", b.escalate_days[r]!, 1, 1000, (v) => set({ escalate_days: { ...b.escalate_days, [r]: v } }))}
            {number("Accepted for days at most", b.accept[r]!.days, 0, 1000, (days) => set({ accept: { ...b.accept, [r]: { ...b.accept[r]!, days } } }))}
            <label><span className="label">Who may accept it?</span><select multiple size={3} className="field" value={b.accept[r]!.by} onChange={(e) => set({ accept: { ...b.accept, [r]: { ...b.accept[r]!, by: [...e.target.selectedOptions].map((o) => o.value) } } })}>
              {["risk-owner", ...departments].map((d) => <option key={d} value={d}>{words(d)}</option>)}</select></label>
          </fieldset>
        ))}
        <div className="max-w-xs">{pick("Escalate to", b.escalate_to, departments, (escalate_to) => set({ escalate_to }))}</div>
      </fieldset>
    </Form>
  );
}
