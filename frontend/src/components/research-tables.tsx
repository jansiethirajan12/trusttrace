import type { Approach, Interval, Reaction } from "@/lib/types";

/** What is measured and how it is called. Shared by the evaluation and by your own experiments. */
export type Unit = "percent" | "days" | "number";
export type Row = [measure: string, label: string, unit: Unit];

export const DETECTION: { title: string; rows: Row[] }[] = [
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
export const REACTION: Row[] = [
  ["reduction", "Exposure removed", "percent"], ["stops_nothing", "Stops no legitimate work", "percent"],
  ["work_stopped", "Pieces of work stopped", "number"], ["disruption", "Disruption points", "number"],
];
export const REACTIONS: Record<Reaction, string> = { disable: "Disable the identity", "revoke-unapproved": "Revoke what is unapproved", recommended: "TrustTrace's choice" };
export const NAMES: Record<Approach, string> = { static: "Fixed rules", graph: "Trust graph", temporal: "Trust graph with time" };

export const number = (v: number, unit: Unit) => (unit === "percent" ? 100 * v : v).toFixed(1);
export const signed = (v: number, unit: Unit) => (v > 0 ? "+" : "") + number(v, unit);

export function Value({ of, unit }: { of?: Interval; unit: Unit }) {
  if (!of || of.mean === null) return <span className="text-muted">nothing to measure</span>;
  return (
    <>
      <span className="tabular-nums">{number(of.mean, unit)}{unit === "percent" && "%"}</span>
      {/* One company says nothing about how much companies differ */}
      {of.n > 1 && <span className="text-muted block text-xs tabular-nums">{number(of.low, unit)} to {number(of.high, unit)}</span>}
    </>
  );
}

export function Comparison<C extends string>({ caption, columns, rows, values }: { caption: string; columns: Record<C, string>; rows: Row[]; values: Record<C, Record<string, Interval | undefined>> }) {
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
