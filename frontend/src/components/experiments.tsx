"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useMayAct, ViewerNote } from "@/components/account";
import { Problem, Section, Wait } from "@/components/basics";
import { Comparison, DETECTION, NAMES, REACTION, REACTIONS, signed, type Row } from "@/components/research-tables";
import { download } from "@/lib/api";
import { count, moment } from "@/lib/format";
import type { Approach, Experiment, ExperimentList, ExperimentSettings } from "@/lib/types";
import { useAction, useApi } from "@/lib/use-api";

const PATH = "/research/experiments";
const PROBLEMS = { random: "Random problems", company: "Demo company" };
const LOSSES = [["lost_events", "Missing log lines"], ["lost_traces", "Missing trace ids"], ["lost_approvals", "Missing approvals"]] as const;

function describe(s: ExperimentSettings): string {
  const lost = LOSSES.filter(([key]) => s[key]).map(([key, name]) => `${s[key]}% ${name.toLowerCase()}`);
  return `${PROBLEMS[s.problems]}, ${count(s.companies, "company", "companies")} ${s.companies > 1 ? "from " : ""}number ${s.first}, ${lost.join(", ") || "complete records"}`;
}

/** Your own small, controlled experiments: choose the companies and what is missing from their records, then measure. */
export function Experiments() {
  const list = useApi<ExperimentList>(PATH);
  const [chosen, choose] = useState<number>();
  const { reload } = list;
  const running = list.data?.running;
  useEffect(() => {
    if (!running) return;
    const again = setInterval(reload, 2000);
    return () => clearInterval(again);
  }, [running, reload]);
  return (
    <Section title="Run your own experiment">
      <Wait on={list}>{(l) => (
        <>
          <p className="mb-5 max-w-3xl">{l.caution}</p>
          <Setup busy={!!l.running} started={reload} />
          <div aria-live="polite">
            {l.running && <p className="my-4" role="status">Measuring: {l.running.done} of {l.running.of} done. {describe(l.running.settings)}, started by {l.running.by}.</p>}
            {l.problem && <Problem>{l.problem}</Problem>}
          </div>
          {l.done.length > 0 && (
            <>
              <h3 className="mt-6 mb-2 font-medium">Finished experiments</h3>
              <ul className="mb-6">{l.done.map((e) => (
                <li key={e.id}><button type="button" aria-expanded={chosen === e.id} onClick={() => choose(chosen === e.id ? undefined : e.id)}
                  className="hover:bg-raised aria-expanded:bg-raised block w-full rounded px-3 py-2 text-left">
                  {e.id}. {describe(e.settings)}
                  <span className="text-muted block text-xs">{moment(e.at)} by {e.by}{e.same_code ? "" : ", with an older version of the code"}</span>
                </button></li>
              ))}</ul>
              {chosen !== undefined && <Outcome key={chosen} id={chosen} />}
            </>
          )}
        </>
      )}</Wait>
    </Section>
  );
}

function Setup({ busy, started }: { busy: boolean; started: () => void }) {
  const [s, set] = useState<ExperimentSettings>({ problems: "random", first: 1, companies: 3, lost_events: 0, lost_traces: 0, lost_approvals: 0 });
  const start = useAction(), mayAct = useMayAct();
  const number = (key: Exclude<keyof ExperimentSettings, "problems">, label: string, min: number, max: number) => (
    <div>
      <label htmlFor={key} className="label">{label}</label>
      <input id={key} type="number" required min={min} max={max} className="field" value={Number.isNaN(s[key]) ? "" : s[key]} onChange={(e) => set({ ...s, [key]: e.target.valueAsNumber })} />
    </div>
  );
  async function send(e: FormEvent) {
    e.preventDefault();
    if (await start.run(PATH, s)) started();
  }
  return (
    <form onSubmit={send} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div>
          <label htmlFor="problems" className="label">Problems</label>
          <select id="problems" className="field" value={s.problems} onChange={(e) => set({ ...s, problems: e.target.value as ExperimentSettings["problems"] })}>
            {Object.entries(PROBLEMS).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        </div>
        {number("companies", "How many companies (1 to 5)", 1, 5)}
        {number("first", "Number of the first one (1 to 1000)", 1, 1000)}
        {LOSSES.map(([key, name]) => <div key={key}>{number(key, `${name}, in percent`, 0, 90)}</div>)}
      </div>
      <div className="flex flex-wrap items-center gap-4">
        <button className="button" disabled={!mayAct || busy || start.busy}>{busy ? "Measuring…" : "Run it"}</button>
        <p className="text-muted text-xs">About 7 seconds per company, twice that if records are missing. Numbers 1 to 30 were part of the evaluation, so their results can be compared with it.</p>
      </div>
      <ViewerNote />
      {start.error && <Problem>{start.error}</Problem>}
    </form>
  );
}

const CHANGED: Row[] = [
  ["links_recall", "Hidden links found", "percent"], ["inflation_recall", "Inflated identities found", "percent"],
  ["inflation_precision", "Reported inflated identities that are real", "percent"], ["targets_found", "Reachable sensitive targets found", "percent"],
  ["alerts_recall", "Drifted identities that raised an alert", "percent"], ["false_alarm_rate", "Healthy identities that raised an alert", "percent"],
  ["gradual_delay_days", "Days until the alert, slow accumulation", "days"],
];

function Outcome({ id }: { id: number }) {
  const made = useApi<Experiment>(`${PATH}/${id}`);
  const [error, setError] = useState<string>();
  const save = () => { setError(undefined); void download(`${PATH}/${id}/report`, `trusttrace-experiment-${id}.md`).catch((e: Error) => setError(e.message)); };
  return (
    <Wait on={made}>{({ result: r }) => (
      <div>
        <div className="mb-4 flex flex-wrap items-center gap-4">
          <button type="button" className="button-quiet" onClick={save}>Download the report</button>
          {r.matches_published !== null && <p className={r.matches_published ? "text-observed" : "text-danger"}>
            {r.matches_published ? "✓ Every value equals the published one for these companies." : "✕ Some values differ from the published ones, although the settings are the same."}</p>}
        </div>
        {error && <Problem>{error}</Problem>}
        {r.change && <Changed change={r.change} />}
        {DETECTION.map(({ title, rows }) => <Comparison key={title} caption={title} columns={NAMES} rows={rows} values={r.summary.approaches} />)}
        <Comparison caption="Ways to react to an inflated identity" columns={REACTIONS} rows={REACTION} values={r.summary.containment} />
      </div>
    )}</Wait>
  );
}

/** The point of a controlled experiment: the same companies twice, and only one thing is different. */
function Changed({ change }: { change: NonNullable<Experiment["result"]["change"]> }) {
  const names = Object.entries(NAMES) as [Approach, string][];
  return (
    <div className="mb-6 overflow-x-auto">
      <table className="w-full min-w-xl table-fixed">
        <caption className="pb-1 text-left font-medium">What the missing records changed, compared with complete ones and the same alert lines</caption>
        <thead className="table-head"><tr><th className="w-2/5">Measure</th>{names.map(([c, name]) => <th key={c}>{name}</th>)}</tr></thead>
        <tbody>{CHANGED.map(([measure, label, unit]) => (
          <tr key={measure} className="border-line border-b align-baseline">
            <th scope="row" className="py-2 pr-4 text-left font-normal">{label}</th>
            {names.map(([c]) => {
              const d = change[c][measure];
              return <td key={c} className="py-2 pr-4 tabular-nums">{!d || d.mean === null ? "nothing to measure" : `${signed(d.mean, unit)}${unit === "percent" ? " points" : ""}`}</td>;
            })}
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}
