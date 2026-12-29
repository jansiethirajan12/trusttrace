"use client";

import { useState, type FormEvent } from "react";
import { useMayAct, ViewerNote } from "./account";
import { COLOR, Problem, Provenance, Section, Wait } from "./basics";
import { Evidence } from "./evidence";
import { useIdentity } from "./use-identity";
import { count } from "@/lib/format";
import type { AssistantAnswer, AssistantFact, IdentityRow, Overview, Status, Writer } from "@/lib/types";
import { useAction, useApi } from "@/lib/use-api";

type About = "one" | "any" | "dates";
const TASKS: { id: string; name: string; about: About }[] = [
  { id: "briefing", name: "Brief a manager", about: "any" },
  { id: "explain", name: "Explain an identity", about: "one" },
  { id: "trade-offs", name: "Weigh the fixes against each other", about: "one" },
  { id: "hypotheses", name: "Suggest possible explanations", about: "one" },
  { id: "next-evidence", name: "Suggest what to check next", about: "one" },
  { id: "compare", name: "Compare two dates", about: "dates" },
];
const QUESTION = { id: "question", name: "Ask your own question", about: "any" as About };

function describe(w: Writer): string {
  if (!w.is_model) return "Answers are put together from fixed sentences, without an AI model. Nothing leaves this computer.";
  return w.leaves_computer ? `Answers are written by ${w.name}. The facts are sent to its maker over the internet.`
    : `Answers are written by ${w.name} on this computer. Nothing leaves it, but an answer can take a few minutes.`;
}

export function ResearchAssistant() {
  const writer = useApi<Writer>("/assistant");
  const company = useApi<Overview>("/overview");
  return (
    <div className="max-w-5xl p-6">
      <header className="mb-6">
        <h1 className="text-xl font-semibold">Research Assistant</h1>
        <p className="text-muted">It explains what was already found. Every sentence must rest on facts you can open.</p>
      </header>
      <Wait on={writer}>{(w) => <Wait on={company}>{(c) => <Desk writer={w} company={c} />}</Wait>}</Wait>
    </div>
  );
}

function Desk({ writer, company }: { writer: Writer; company: Overview }) {
  const [identity, choose] = useIdentity();
  const list = useApi<IdentityRow[]>("/identities");
  const mayAct = useMayAct();
  const ask = useAction<AssistantAnswer>();
  const [taskId, setTaskId] = useState("briefing");
  const [question, setQuestion] = useState("");
  const [until, setUntil] = useState(company.as_of.slice(0, 10));
  const [since, setSince] = useState("");
  const tasks = writer.is_model ? [...TASKS, QUESTION] : TASKS;
  const task = tasks.find((t) => t.id === taskId)!;
  const ready = mayAct && !ask.busy && (task.about !== "one" || identity !== null)
    && (task.about !== "dates" || (since !== "" && until !== "")) && (task !== QUESTION || question.trim() !== "");

  function send(e: FormEvent) {
    e.preventDefault();
    void ask.run("/assistant/answers", {
      task: task.id,
      ...(task.about === "dates" ? { since: `${since}T00:00:00Z`, until: `${until}T00:00:00Z` } : identity ? { identity } : {}),
      ...(task === QUESTION ? { question } : {}),
    });
  }

  return (
    <>
      <form onSubmit={send} className="mb-8 space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label htmlFor="task" className="label">What do you need?</label>
            <select id="task" className="field" value={taskId} onChange={(e) => setTaskId(e.target.value)}>
              {tasks.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
          {task.about === "dates" ? (
            <div className="grid grid-cols-2 gap-4">
              <div><label htmlFor="since" className="label">From</label>
                <input id="since" type="date" className="field" min={company.records_begin.slice(0, 10)} max={until} value={since} onChange={(e) => setSince(e.target.value)} /></div>
              <div><label htmlFor="until" className="label">To</label>
                <input id="until" type="date" className="field" min={since} max={company.as_of.slice(0, 10)} value={until} onChange={(e) => setUntil(e.target.value)} /></div>
            </div>
          ) : (
            <div>
              <label htmlFor="about" className="label">About</label>
              <select id="about" className="field font-mono" value={identity ?? ""} onChange={(e) => choose(e.target.value || null)}>
                <option value="">{task.about === "one" ? "Choose an identity" : "the whole company"}</option>
                {list.data?.map((r) => <option key={r.id} value={r.id}>{r.id}</option>)}
              </select>
              {list.error && <Problem>{list.error}</Problem>}
            </div>
          )}
        </div>
        {task === QUESTION && (
          <div><label htmlFor="question" className="label">Your question</label>
            <textarea id="question" className="field" rows={2} maxLength={500} value={question} onChange={(e) => setQuestion(e.target.value)} /></div>
        )}
        <div className="flex flex-wrap items-center gap-4">
          <button className="button" disabled={!ready}>{ask.busy ? "Writing…" : "Write it"}</button>
          <p className="text-muted text-xs">{describe(writer)}</p>
        </div>
        <ViewerNote />
      </form>
      {ask.error && <Problem>{ask.error}</Problem>}
      <div aria-live="polite">{ask.data && !ask.busy && <Answer a={ask.data} />}</div>
    </>
  );
}

const TITLES: Record<string, string> = { fact: "What the facts say", hypothesis: "Possible explanations, none of them proven", "next-step": "What to do next" };

function Answer({ a }: { a: AssistantAnswer }) {
  const facts = new Map(a.facts.map((f) => [f.id, f]));
  return (
    <>
      <p className="text-muted mb-5">About {a.about}, written by {a.writer === "built-in" ? "the built-in writer" : a.writer}. {a.note}</p>
      {Object.entries(TITLES).map(([kind, title]) => {
        const said = a.statements.filter((s) => s.kind === kind);
        return said.length > 0 && (
          <Section key={kind} title={title}>
            <ul className="space-y-4">
              {said.map((s) => (
                <li key={s.text}>
                  <p className="max-w-3xl break-words">{s.text}</p>
                  <div className="mt-1 flex flex-wrap items-baseline gap-x-4">
                    <Known status={s.status} />
                    <details className="text-xs">
                      <summary className="text-muted cursor-pointer">rests on {count(s.sources.length, "fact")}</summary>
                      <Facts items={s.sources.flatMap((id) => facts.get(id) ?? [])} />
                    </details>
                  </div>
                </li>
              ))}
            </ul>
          </Section>
        );
      })}
      {a.withheld.length > 0 && (
        <Section title="Withheld">
          <p className="mb-3">{count(a.withheld.length, "sentence")} did not match the facts. Do not rely on {a.withheld.length === 1 ? "it" : "them"}.</p>
          <ul className="text-muted space-y-3">
            {a.withheld.map((w, i) => <li key={i}><s className="break-words">{w.text}</s><p className="text-danger text-xs">This sentence {w.reason}.</p></li>)}
          </ul>
        </Section>
      )}
      <Section title="Check it yourself">
        <p className="text-muted max-w-2xl">Names, numbers, dates and serious words are checked automatically. Whether a sentence draws the right conclusion is not, so compare it with its facts before you use it.</p>
        <details className="mt-3"><summary className="cursor-pointer">All {count(a.facts.length, "fact")} that were available</summary><Facts items={a.facts} /></details>
      </Section>
    </>
  );
}

function Known({ status }: { status: string }) {
  if (!status) return null;
  return status in COLOR ? <Provenance status={status as Status} /> : <span className="text-xs">{status}</span>;
}

function Facts({ items }: { items: AssistantFact[] }) {
  return (
    <ul className="border-line mt-2 space-y-3 border-l pl-4 text-xs">
      {items.map((f) => (
        <li key={f.id}><p className="max-w-3xl break-words">{f.text}</p>
          <div className="mt-0.5 flex flex-wrap items-baseline gap-x-4"><Known status={f.status} /><Evidence ids={f.evidence} /></div></li>
      ))}
    </ul>
  );
}
