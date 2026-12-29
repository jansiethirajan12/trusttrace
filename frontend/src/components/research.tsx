"use client";

import { useState } from "react";
import { Section, Wait } from "@/components/basics";
import type { Approach, DataSet, Interval, Reaction, Research, ResearchResults } from "@/lib/types";
import { useApi } from "@/lib/use-api";

type Unit = "percent" | "days" | "number";
type Row = [measure: string, label: string, unit: Unit];

const DETECTION: { title: string; rows: Row[] }[] = [
  { title: "Hidden relationships", rows: [["links_recall", "Hidden links found", "percent"], ["links_precision", "Reported links that are real", "percent"]] },
  { title: "Authority", rows: [
    ["lineage_accuracy", "Permission routes reconstructed exactly", "percent"], ["inflation_recall", "Inflated identities found", "percent"],
    ["inflation_precision", "Reported inflated identities that are real", "percent"], ["targets_found", "Reachable sensitive targets found", "percent"],
  ] },
  { title: "Drift", rows: [
    ["alerts_recall", "Drifted identities that raised an alert", "percent"], ["false_alarm_rate", "Healthy identities that raised an alert", "percent"],
    ["delay_days", "Days until the alert, all new problems", "days"], ["gradual_delay_days", "Days until the alert, slow accumulation", "days"],
  ] },
];
const REACTION: Row[] = [
  ["reduction", "Exposure removed", "percent"], ["stops_nothing", "Stops no legitimate work", "percent"],
  ["work_stopped", "Pieces of work stopped", "number"], ["disruption", "Disruption points", "number"],
];
const REACTIONS: Record<Reaction, string> = { disable: "Disable the identity", "revoke-unapproved": "Revoke what is unapproved", recommended: "TrustTrace's choice" };
const NAMES: Record<Approach, string> = { static: "Fixed rules", graph: "Trust graph", temporal: "Trust graph with time" };
const DATA: Record<DataSet, string> = { company: "Demo company", random: "Random problems", damaged: "Damaged records" };
const DIFFERENCES: Record<string, [label: string, unit: Unit]> = {
  links_recall: ["Hidden links found", "percent"], inflation_recall: ["Inflated identities found", "percent"], gradual_delay_days: ["Days until the alert", "days"],
  disruption: ["Disruption points", "number"], reduction: ["Exposure removed", "percent"],
};

const number = (v: number, unit: Unit) => (unit === "percent" ? 100 * v : v).toFixed(1);
const signed = (v: number, unit: Unit) => (v > 0 ? "+" : "") + number(v, unit);

function Value({ of, unit }: { of?: Interval; unit: Unit }) {
  if (!of || of.mean === null) return <span className="text-muted">nothing to measure</span>;
  return (
    <>
      <span className="tabular-nums">{number(of.mean, unit)}{unit === "percent" && "%"}</span>
      <span className="text-muted block text-xs tabular-nums">{number(of.low, unit)} to {number(of.high, unit)}</span>
    </>
  );
}

function Comparison<C extends string>({ caption, columns, rows, values }: { caption: string; columns: Record<C, string>; rows: Row[]; values: Record<C, Record<string, Interval | undefined>> }) {
  const names = Object.entries(columns) as [C, string][];
  return (
    <div className="mb-6 overflow-x-auto">
      <table className="w-full min-w-xl table-fixed">
        <caption className="pb-1 text-left font-medium">{caption}</caption>
        <thead className="table-head"><tr><th className="w-2/5">Measure</th>{names.map(([c, name]) => <th key={c}>{name}</th>)}</tr></thead>
        <tbody>
          {rows.map(([measure, label, unit]) => (
            <tr key={measure} className="border-line border-b align-baseline">
              <th scope="row" className="py-2 pr-4 text-left font-normal">{label}</th>
              {names.map(([c]) => <td key={c} className="py-2 pr-4"><Value of={values[c][measure]} unit={unit} /></td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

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
    </div>
  );
}
