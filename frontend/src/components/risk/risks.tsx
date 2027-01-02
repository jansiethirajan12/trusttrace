"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { ActingAs, DeskProvider, useDesk } from "../access/acting";
import { Figure, Problem, Section, Wait } from "../basics";
import { QuestionList, QuestionText } from "../register/register";
import { NewRiskForm } from "./forms";
import { MethodSection } from "./method";
import { Risk } from "./risk";
import { count, day, words } from "@/lib/format";
import type { Organisation, RiskRow, RiskSummary } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export function RiskScreen() {
  const organisations = useApi<Organisation[]>("/governance/organisations");
  return (
    <Wait on={organisations}>{(all) => (all[0] ? <Risks org={all[0].id} /> : (
      <div className="p-6">
        <h1 className="mb-2 text-xl font-semibold">Technology Risk</h1>
        <p>No organisation is stored yet. Run this in the backend folder:</p>
        <pre className="bg-panel border-line mt-3 max-w-xl overflow-x-auto rounded border p-3 font-mono text-xs">python -m trusttrace.manage seed-bank</pre>
      </div>
    ))}</Wait>
  );
}

function Risks({ org }: { org: string }) {
  const base = `/governance/${encodeURIComponent(org)}/risks`;
  const summary = useApi<RiskSummary>(base);
  const router = useRouter(), here = usePathname(), chosen = useSearchParams().get("risk");
  const open = (id: string | null) => router.push(id ? `${here}?risk=${encodeURIComponent(id)}` : here);
  const [played, setPlayed] = useState("");
  const [round, setRound] = useState(0);
  const changed = () => { summary.reload(); setRound((r) => r + 1); };
  return (
    <Wait on={summary}>{(s) => (
      <DeskProvider value={{ base, summary: s, person: s.acting_as ?? played, choose: setPlayed, changed }}>
        <div className="h-full overflow-y-auto p-6">
          <div className="max-w-5xl">
            {summary.error && <Problem>{summary.error}</Problem>}
            {chosen && <button type="button" className="text-muted hover:text-text mb-4 text-xs underline underline-offset-3" onClick={() => open(null)}>Back to all risks</button>}
            <div className="mb-6"><ActingAs /></div>
            {chosen ? <Risk key={chosen} id={chosen} round={round} /> : <Overview onOpen={open} />}
          </div>
        </div>
      </DeskProvider>
    )}</Wait>
  );
}

/** Words for the status, so that an accepted risk never sounds like a solved one. */
export function state(r: RiskRow): string {
  if (r.status === "accepted") return `accepted until ${day(r.accepted_until!)}`;
  if (r.status === "acceptance-expired") return `acceptance ended on ${day(r.accepted_until!)}`;
  return words(r.status);
}

function Overview({ onOpen }: { onOpen: (id: string) => void }) {
  const { summary: s } = useDesk<RiskSummary>();
  const [from, setFrom] = useState<string>();
  if (!s.methods.length) return <><h1 className="mb-2 text-xl font-semibold">Technology Risk</h1><p>This organisation has no method yet. An administrator has to write the first one through the API before a risk can be rated.</p></>;
  const bank = s.organisation, live = s.risks.filter((r) => r.status !== "closed");
  const loose = s.concerns.filter((c) => !c.risks.length), covered = s.concerns.filter((c) => c.risks.length);
  return (
    <>
      <header className="mb-6">
        <h1 className="text-xl font-semibold">Technology Risk</h1>
        <p className="text-muted">What could go wrong at {bank.name}, how bad would it be, what is shown to help, and who decided what to do?</p>
        <p className="text-muted mt-1 text-xs">{bank.name} is fictional{bank.fixed_day && `. Its story stands still on ${day(bank.today)}, and every date is judged from that day`}. People judge, the method only calculates.</p>
      </header>
      <Section title="At a glance">
        <div className="flex flex-wrap gap-x-8 gap-y-4">
          <Figure value={live.length} label="open risks" />
          <Figure value={live.filter((r) => r.above).length} label="above the limit of the bank" alarming={live.some((r) => r.above)} />
          <Figure value={live.filter((r) => r.residual === null).length} label="without a confirmed rating" />
          <Figure value={live.filter((r) => r.outdated).length} label="with a rating that is out of date" />
          <Figure value={live.filter((r) => r.escalated).length} label="waiting too long" />
        </div>
      </Section>
      <Section title="All risks">
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="All risks">
          <table className="w-full min-w-[44rem]">
            <thead className="table-head"><tr><th scope="col">Risk</th><th scope="col">Without controls</th><th scope="col">With controls</th><th scope="col">Limit</th><th scope="col">Where it stands</th></tr></thead>
            <tbody>{s.risks.map((r) => (
              <tr key={r.id} className="border-line border-b align-top [&>*]:py-2.5 [&>*]:pr-4">
                <th scope="row" className="text-left font-normal">
                  <button type="button" className="text-left font-medium underline-offset-3 hover:underline" onClick={() => onOpen(r.id)}>{r.name}</button>
                  <span className="text-muted block text-xs">{words(r.category)}, {r.owner ?? "nobody is on record"}</span></th>
                <td>{r.inherent ?? <span className="text-muted">not rated</span>}</td>
                <td>{r.residual ?? <span className="text-muted">not rated</span>}{r.above && <span className="text-danger block text-xs">above the limit</span>}</td>
                <td>{r.appetite}</td>
                <td>{state(r)}{r.outdated && <span className="text-muted block text-xs">rating out of date</span>}{r.escalated && <span className="text-danger block text-xs">waiting too long</span>}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </Section>
      <Section title={`${count(s.questions.length, "thing does", "things do")} not fit`}>
        {!s.questions.length && <p>Every risk is rated, decided and within its dates.</p>}
        <QuestionList questions={s.questions} onOpen={onOpen} />
      </Section>
      <Section title="Found in Access Governance">
        <p className="text-muted mb-4 max-w-3xl">Access that does not fit can be the cause of a risk. It is not a risk by itself: somebody has to say what could happen.</p>
        {!loose.length && <p>Every finding is already part of a risk.</p>}
        <ul className="space-y-5">{loose.map(({ question: q }) => {
          const key = q.rule + q.record + q.what;
          return (
            <li key={key}>
              <p className="font-medium">{q.name}</p><QuestionText q={q} />
              <button type="button" className="button-quiet mt-2" aria-expanded={from === key} aria-label={`Register a risk from: ${q.name}, ${q.what}`} onClick={() => setFrom(from === key ? undefined : key)}>Register a risk from this</button>
              {from === key && <NewRiskForm from={q} onDone={onOpen} />}
            </li>
          );
        })}</ul>
        {covered.length > 0 && <h3 className="mt-6 mb-2 font-medium">Already part of a risk</h3>}
        <ul className="space-y-2">{covered.map(({ question: q, risks }) => (
          <li key={q.rule + q.record + q.what}>{q.name}: {q.what}{" "}{risks.map((r) => <button key={r.id} type="button" className="decoration-muted mr-3 underline underline-offset-3" onClick={() => onOpen(r.id)}>{r.name}</button>)}</li>
        ))}</ul>
      </Section>
      <Section title="Another risk">
        <button type="button" className="button-quiet" aria-expanded={from === "new"} onClick={() => setFrom(from === "new" ? undefined : "new")}>Register a risk</button>
        {from === "new" && <NewRiskForm onDone={onOpen} />}
      </Section>
      <MethodSection />
    </>
  );
}
