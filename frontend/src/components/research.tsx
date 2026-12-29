"use client";

import { useState } from "react";
import { Section, Wait } from "@/components/basics";
import { Comparison, DETECTION, NAMES, REACTION, REACTIONS, signed, Value, type Unit } from "@/components/research-tables";
import { Experiments } from "@/components/experiments";
import type { DataSet, Research, ResearchResults } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const DATA: Record<DataSet, string> = { company: "Demo company", random: "Random problems", damaged: "Damaged records" };
const DIFFERENCES: Record<string, [label: string, unit: Unit]> = {
  links_recall: ["Hidden links found", "percent"], inflation_recall: ["Inflated identities found", "percent"], gradual_delay_days: ["Days until the alert", "days"],
  disruption: ["Disruption points", "number"], reduction: ["Exposure removed", "percent"],
};

function Hypotheses({ of }: { of: ResearchResults }) {
  return (
    <Section title="Four claims, tested">
      <ul>
        {of.hypotheses.map((h) => (
          <li key={h.id} className="border-line grid gap-x-6 gap-y-1 border-b py-3 md:grid-cols-[8rem_1fr]">
            <strong className="font-semibold first-letter:uppercase">{h.verdict}</strong>
            <div>
              <p>{h.claim}</p>
              <p className="text-muted mt-1 text-xs">Rule set beforehand: {h.rule}</p>
              <ul className="mt-1 text-xs">
                {(Object.keys(h.differences) as DataSet[]).flatMap((data) => Object.entries(h.differences[data] ?? {}).map(([measure, d]) => {
                  const [label, unit] = DIFFERENCES[measure] ?? [measure, "number"];
                  if (!d) return null;
                  return (
                    <li key={data + measure}>
                      {DATA[data]}, {label.toLowerCase()}: {d.mean === null ? "nothing to measure"
                        : `${signed(d.mean, unit)}${unit === "percent" ? " points" : ""} (${signed(d.low, unit)} to ${signed(d.high, unit)})`}
                    </li>
                  );
                }))}
              </ul>
            </div>
          </li>
        ))}
      </ul>
      <p className="text-muted mt-3 max-w-3xl text-xs">{of.setup.verdict_rule}</p>
    </Section>
  );
}

function Results({ of }: { of: ResearchResults }) {
  const [data, setData] = useState<DataSet>("random");
  const { summary, setup, timing } = of;
  const evidence = summary[data].evidence.all;
  return (
    <>
      {of.state === "outdated" && <p role="alert" className="text-danger mb-4">The code has changed since these experiments ran. The results describe an older version.</p>}
      <p className="mb-6 max-w-3xl">
        Three approaches looked at {setup.test_seeds.length} fictional companies per data set, with problems planted in known places. Alert lines were chosen
        on {setup.calibration_seeds.length} other companies. These are results on made-up data; they do not show how well this works in a real company.
      </p>
      <Hypotheses of={of} />
      <Section title="All measurements" aside={
        <label className="flex items-center gap-2 text-xs">Data
          <select className="field" value={data} onChange={(e) => setData(e.target.value as DataSet)}>
            {(Object.keys(setup.datasets) as DataSet[]).map((d) => <option key={d} value={d}>{DATA[d]}</option>)}
          </select>
        </label>}>
        <p className="mb-1 max-w-3xl">{setup.datasets[data]}</p>
        <p className="text-muted mb-5 text-xs">Mean over the companies, with the 95% interval below it.</p>
        {DETECTION.map(({ title, rows }) => <Comparison key={title} caption={title} columns={NAMES} rows={rows} values={summary[data].approaches} />)}
        <Comparison caption="Ways to react to an inflated identity" columns={REACTIONS} rows={REACTION} values={summary[data].containment} />
        <p className="mb-1 font-medium">Evidence</p>
        <dl className="flex flex-wrap gap-x-10 gap-y-2">
          <div><dt className="text-muted text-xs">Statements that lead to stored records</dt><dd><Value of={evidence.resolves} unit="percent" /></dd></div>
          <div><dt className="text-muted text-xs">Statements whose records name the subject</dt><dd><Value of={evidence.mentions_subject} unit="percent" /></dd></div>
        </dl>
      </Section>
      <Section title="Time as the company grows">
        <div className="overflow-x-auto">
          <table className="w-full min-w-xl">
            <thead className="table-head"><tr><th>Records</th><th>Events</th><th>Discover</th><th>Drift</th><th>Rehearse one identity</th><th>Recommend a fix</th></tr></thead>
            <tbody>
              {timing.rows.map((t) => (
                <tr key={t.copies} className="border-line border-b tabular-nums">
                  <td className="py-2">{t.nodes.toLocaleString("en")}</td><td>{t.events.toLocaleString("en")}</td>
                  {[t.seconds.discover, t.seconds.drift, t.seconds.rehearse, t.seconds.contain].map((s, i) => <td key={i}>{s.toFixed(3)} s</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-muted mt-2 text-xs">Median of three runs on one computer: {timing.computer}.</p>
      </Section>
    </>
  );
}

export function ResearchLab() {
  const research = useApi<Research>("/research");
  return (
    <div className="max-w-5xl p-6">
      <h1 className="mb-2 text-xl font-semibold">Research Lab</h1>
      <Wait on={research}>
        {(r) => r.state === "pending"
          ? <p>Pending: no experiment has been run, so there are no results to show.</p>
          : <Results of={r} />}
      </Wait>
      <Experiments />
    </div>
  );
}
