"use client";

import { Figure, Id, Section, Wait } from "../basics";
import { Evidence } from "../evidence";
import { Investigation } from "../investigation";
import { HistoryChart } from "./history-chart";
import { day, identityPath, percent, words } from "@/lib/format";
import type { Drift, Use } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const PATTERN: Record<string, string> = {
  quiet: "It never crossed the alert line.",
  standing: "It was already over the alert line when the records begin.",
  sudden: "It crossed the alert line with one large jump.",
  gradual: "It crossed the alert line slowly. No single week up to then looked alarming, which is why this is easy to miss.",
};
const MEANING: Record<string, string> = {
  permission: "power given directly, without approval", delegation: "power passed on to it, without approval",
  behaviour: "things it did without approval", ownership: "nobody clearly responsible",
  lifecycle: "still in use after it should have ended", dependency: "links nobody declared",
};

export function DriftScreen() {
  return (
    <Investigation title="Trust Drift" question="How far has this identity moved from what was approved, when did it start, and what does it really do?">
      {(id) => <Story id={id} />}
    </Investigation>
  );
}

function Story({ id }: { id: string }) {
  const drift = useApi<Drift>(identityPath(id, "/drift"));
  const uses = useApi<Use[]>(identityPath(id, "/behaviour"));
  return (
    <>
      <Wait on={drift}>{(d) => (
        <>
          <Section title={id}>
            <div className="flex flex-wrap items-end gap-8">
              <Figure value={d.score} label="trust drift today, 0 to 100" alarming={d.score >= d.alert_line} />
              <p className="max-w-lg">{PATTERN[d.pattern]}{d.first_alert && <span className="text-muted"> First over the line in the week of {day(d.first_alert)}.</span>}{d.pattern !== "quiet" && d.score < d.alert_line && " Today it is below the line again."}</p>
            </div>
          </Section>
          {d.history.length > 0 && <Section title="Week by week"><HistoryChart points={d.history} alertLine={d.alert_line} /></Section>}
          {Object.keys(d.by_dimension).length > 0 && <Section title="What it is made of"><Dimensions parts={d.by_dimension} /></Section>}
          {d.timeline.length > 0 && <Section title="What happened"><Timeline drift={d} /></Section>}
        </>
      )}</Wait>
      <Section title="Approved against observed"><Wait on={uses}>{(u) => <Behaviour uses={u} />}</Wait></Section>
    </>
  );
}

/** One measure in several parts: same colour, compared by length. */
function Dimensions({ parts }: { parts: Drift["by_dimension"] }) {
  const rows = Object.entries(parts).sort(([, a], [, b]) => b! - a!);
  return (
    <>
      <ul className="max-w-2xl space-y-2">
        {rows.map(([name, score]) => (
          <li key={name} className="grid grid-cols-[6rem_1fr_3rem] items-center gap-3" title={MEANING[name]}>
            <span>{name}</span>
            <span className="h-2.5"><span className="bg-muted block h-full rounded-r" style={{ width: `${score}%` }} /></span>
            <span className="text-right tabular-nums">{score}</span>
            <span className="text-muted col-span-2 col-start-2 -mt-1.5 text-xs">{MEANING[name]}</span>
          </li>
        ))}
      </ul>
      <p className="text-muted mt-3 max-w-2xl text-xs">Each number is what that part would score alone. Together they give the total, which can never pass 100, so they do not simply add up.</p>
    </>
  );
}

function Timeline({ drift }: { drift: Drift }) {
  return (
    <><p className="text-muted mb-3 text-xs">A filled dot is still open. An empty one is over: a problem that was solved, or a single action in the past.</p>
    <ol className="border-line ml-1 border-l">
      {drift.timeline.map((s, i) => (
        <li key={i} className="relative pb-4 pl-5 last:pb-0">
          <span className={`absolute top-1.5 -left-[4.5px] size-2 rounded-full ${s.resolved || s.dimension === "behaviour" ? "border-muted bg-page border" : "bg-muted"}`} aria-hidden="true" />
          <p className="text-muted text-xs">{day(s.date)}{s.resolved && <>, solved on {day(s.resolved)}</>}, {s.dimension}{s.confidence < 1 ? `, ${percent(s.confidence)} confidence` : ""}</p>
          <p>{s.detail}</p>
          <Evidence ids={s.evidence} />
        </li>
      ))}
    </ol></>
  );
}

function Behaviour({ uses }: { uses: Use[] }) {
  if (!uses.length) return <p className="text-muted">It holds no permissions and the logs show no activity.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead className="table-head"><tr><th>Permission</th><th>Verdict</th><th className="text-right">Used</th><th className="text-right">Refused</th><th>Last used</th><th>Latest log entries</th></tr></thead>
        <tbody>
          {uses.map((u) => (
            <tr key={`${u.resource}#${u.action}`} className="border-line border-b align-baseline">
              <td className="py-2 pr-4"><Id>{`${u.resource}#${u.action}`}</Id></td>
              <td className={`pr-4 whitespace-nowrap ${u.verdict.includes("approved") ? "text-danger" : ""}`}>{words(u.verdict)}</td>
              <td className="pr-4 text-right tabular-nums">{u.times_used}</td>
              <td className="pr-4 text-right tabular-nums">{u.refused || ""}</td>
              <td className="pr-4 whitespace-nowrap">{u.last_used ? day(u.last_used) : ""}</td>
              <td><Evidence ids={[...u.evidence].reverse()} show={2} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-muted mt-3 text-xs">Approval is judged as it stands today. The timeline judges each event by its own date.</p>
    </div>
  );
}
