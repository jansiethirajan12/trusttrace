"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { ActingAs, DeskProvider, useDesk } from "../access/acting";
import { Figure, Problem, Section, Wait } from "../basics";
import { QuestionList } from "../register/register";
import { Control } from "./control";
import { NewControlForm } from "./forms";
import { count, day, percent, words } from "@/lib/format";
import type { Conclusion, ControlSummary, Organisation } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export function ControlScreen() {
  const organisations = useApi<Organisation[]>("/governance/organisations");
  return (
    <Wait on={organisations}>{(all) => (all[0] ? <Controls org={all[0].id} /> : (
      <div className="p-6">
        <h1 className="mb-2 text-xl font-semibold">Control Assurance</h1>
        <p>No organisation is stored yet. Run this in the backend folder:</p>
        <pre className="bg-panel border-line mt-3 max-w-xl overflow-x-auto rounded border p-3 font-mono text-xs">python -m trusttrace.manage seed-bank</pre>
      </div>
    ))}</Wait>
  );
}

function Controls({ org }: { org: string }) {
  const base = `/governance/${encodeURIComponent(org)}/controls`;
  const summary = useApi<ControlSummary>(base);
  const router = useRouter(), here = usePathname(), chosen = useSearchParams().get("control");
  const open = (id: string | null) => router.push(id ? `${here}?control=${encodeURIComponent(id)}` : here);
  const [played, setPlayed] = useState("");
  const [round, setRound] = useState(0);
  const changed = () => { summary.reload(); setRound((r) => r + 1); };
  return (
    <Wait on={summary}>{(s) => (
      <DeskProvider value={{ base, summary: s, person: s.acting_as ?? played, choose: setPlayed, changed }}>
        <div className="h-full overflow-y-auto p-6">
          <div className="max-w-5xl">
            {summary.error && <Problem>{summary.error}</Problem>}
            {chosen && <button type="button" className="text-muted hover:text-text mb-4 text-xs underline underline-offset-3" onClick={() => open(null)}>Back to all controls</button>}
            <div className="mb-6"><ActingAs /></div>
            {chosen ? <Control key={chosen} id={chosen} round={round} /> : <Overview onOpen={open} />}
          </div>
        </div>
      </DeskProvider>
    )}</Wait>
  );
}

function Said({ c }: { c: Conclusion }) {
  return <span className={c.code === "failed" || c.code === "inadequate" ? "text-danger" : c.good ? "" : "text-muted"}>{c.says}</span>;
}

function Overview({ onOpen }: { onOpen: (id: string) => void }) {
  const { summary: s } = useDesk<ControlSummary>();
  const router = useRouter();
  const [adding, setAdding] = useState(false);
  const bank = s.organisation, live = s.controls.filter((c) => c.status === "in-operation");
  const shown = live.filter((c) => c.operation.code === "effective" || c.operation.code === "partly"), failed = live.filter((c) => c.operation.code === "failed");
  // An issue or an exception has no page here. What has to be done about it is on the page of its control, or in the register.
  const openRecord = (id: string) => {
    const control = [id, ...s.questions.filter((q) => q.record === id && q.kind === "issue").flatMap((q) => q.involved)].find((i) => s.controls.some((c) => c.id === i));
    if (control) onOpen(control); else router.push(`/register?record=${encodeURIComponent(id)}`);
  };
  return (
    <>
      <header className="mb-6">
        <h1 className="text-xl font-semibold">Control Assurance</h1>
        <p className="text-muted">Which controls does {bank.name} have, are they the right ones, and what shows that they really work?</p>
        <p className="text-muted mt-1 text-xs">{bank.name} is fictional{bank.fixed_day && `. Its story stands still on ${day(bank.today)}, and every date is judged from that day`}. People test, and the conclusion is calculated from what they found.</p>
      </header>
      <Section title="At a glance">
        <div className="flex flex-wrap gap-x-8 gap-y-4">
          <Figure value={live.length} label="controls in operation" />
          <Figure value={live.filter((c) => c.counts).length} label="may lower a risk today" />
          <Figure value={failed.length} label="were shown not to work" alarming={failed.length > 0} />
          <Figure value={live.length - shown.length - failed.length} label="are not concluded" />
        </div>
      </Section>
      <Section title="All controls">
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="All controls">
          <table className="w-full min-w-[44rem]">
            <thead className="table-head"><tr><th scope="col">Control</th><th scope="col">Is it the right one? (design)</th><th scope="col">Does it work? (operation)</th><th scope="col">May lower a risk</th></tr></thead>
            <tbody>{s.controls.map((c) => (
              <tr key={c.id} className="border-line border-b align-top [&>*]:py-2.5 [&>*]:pr-4">
                <th scope="row" className="text-left font-normal">
                  <button type="button" className="text-left font-medium underline-offset-3 hover:underline" onClick={() => onOpen(c.id)}>{c.name}</button>
                  <span className="text-muted block text-xs">{words(c.status)}, {c.nature}, {c.owner ?? "nobody is on record"}</span></th>
                <td><Said c={c.design} /></td><td><Said c={c.operation} /></td><td>{c.counts ? "yes" : <span className="text-muted">no</span>}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </Section>
      <Section title={`${count(s.questions.length, "thing does", "things do")} not fit`}>
        {!s.questions.length && <p>Every control is tested, and every deficiency has an owner.</p>}
        <QuestionList questions={s.questions} onOpen={openRecord} />
      </Section>
      <Section title="Another control">
        <button type="button" className="button-quiet" aria-expanded={adding} onClick={() => setAdding(!adding)}>Describe a control</button>
        {adding && <NewControlForm onDone={onOpen} />}
      </Section>
      <Section title="How a control is tested here">
        <p className="text-muted mb-3 max-w-3xl">Rules of the fictional bank, chosen for this prototype. They are not a norm, and a real bank decides its own.</p>
        <div className="max-w-3xl space-y-4">
          <div><h3 className="font-medium">Design: five questions, and every answer must be yes</h3>
            <ol className="list-decimal pl-5">{Object.values(s.standard.questions).map((q) => <li key={q}>{q}</li>)}</ol></div>
          <div><h3 className="font-medium">Operation: enough real cases, with accepted evidence for the whole period</h3>
            <p>Look at least at: {Object.entries(s.standard.sample).map(([often, n]) => `${n} if ${words(often)}`).join(", ")}. Or at all, if there were fewer. Up to {percent(s.standard.tolerated)} may go wrong, and then the control works only with gaps.</p></div>
          <div><h3 className="font-medium">Ways to test</h3>
            <ul className="list-disc pl-5">{Object.entries(s.standard.ways).map(([way, text]) => <li key={way}>{words(way)}: {text}</li>)}</ul></div>
        </div>
      </Section>
    </>
  );
}
