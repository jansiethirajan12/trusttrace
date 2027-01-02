"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Figure, Problem, Section, Wait } from "../basics";
import { NewRecordForm } from "./forms";
import { RecordDetails } from "./record";
import { count, day, words } from "@/lib/format";
import type { GovernanceModel, OpenQuestion, Organisation, RegisterRow, RegisterSummary } from "@/lib/types";
import { useApi } from "@/lib/use-api";

/** Which record is open is part of the address, so it can be shared and the browser's back button works. */
function useRecord(): [string | null, (id: string | null) => void] {
  const router = useRouter(), here = usePathname(), chosen = useSearchParams().get("record");
  return [chosen, (id) => router.push(id ? `${here}?record=${encodeURIComponent(id)}` : here)];
}

export function RegisterScreen() {
  const organisations = useApi<Organisation[]>("/governance/organisations");
  return (
    <Wait on={organisations}>{(all) => (all[0] ? <Register org={all[0].id} /> : (
      <div className="p-6">
        <h1 className="mb-2 text-xl font-semibold">Enterprise Register</h1>
        <p>No organisation is stored yet. Run this in the backend folder:</p>
        <pre className="bg-panel border-line mt-3 max-w-xl overflow-x-auto rounded border p-3 font-mono text-xs">python -m trusttrace.manage seed-bank</pre>
      </div>
    ))}</Wait>
  );
}

function Register({ org }: { org: string }) {
  const base = `/governance/${encodeURIComponent(org)}`;
  const summary = useApi<RegisterSummary>(`${base}/records`);
  const model = useApi<GovernanceModel>("/governance/model");
  const [chosen, choose] = useRecord();
  return (
    <Wait on={model}>{(m) => (
      <Wait on={summary}>{(s) => (
        <div className="flex h-full flex-col lg:flex-row">
          <aside aria-label="Records" className="border-line flex max-h-72 shrink-0 flex-col border-b lg:max-h-none lg:w-72 lg:border-r lg:border-b-0">
            <Choices rows={s.records} model={m} chosen={chosen} onChoose={choose} />
          </aside>
          <div className="min-w-0 flex-1 overflow-y-auto p-6">
            <div className="max-w-5xl">
              {summary.error && <Problem>{summary.error}</Problem>}
              {chosen ? <RecordDetails key={chosen} id={chosen} base={base} model={m} records={s.records} onOpen={choose} onChanged={summary.reload} />
                : <Overview summary={s} model={m} base={base} onOpen={choose} onChanged={summary.reload} />}
            </div>
          </div>
        </div>
      )}</Wait>
    )}</Wait>
  );
}

function Choices({ rows, model, chosen, onChoose }: { rows: RegisterRow[]; model: GovernanceModel; chosen: string | null; onChoose: (id: string | null) => void }) {
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState("");
  const wanted = search.trim().toLowerCase();
  const shown = rows.filter((r) => (!kind || r.kind === kind) && (r.name.toLowerCase().includes(wanted) || r.id.includes(wanted)));
  return (
    <>
      <div className="space-y-2 p-3">
        <input type="search" className="field" aria-label="Find a record" placeholder="Find a record" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select className="field" aria-label="Kind of record" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">All kinds</option>
          {model.kinds.map((k) => <option key={k.name} value={k.name}>{k.plural}</option>)}
        </select>
        {chosen && <button type="button" className="text-muted hover:text-text text-xs underline underline-offset-3" onClick={() => onChoose(null)}>Back to all open questions</button>}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {model.kinds.map((k) => {
          const mine = shown.filter((r) => r.kind === k.name);
          return mine.length > 0 && (
            <section key={k.name} aria-label={k.plural} className="mb-3">
              <h2 className="text-muted px-2 py-1 text-xs">{k.plural}</h2>
              <ul>{mine.map((r) => (
                <li key={r.id}>
                  <button type="button" aria-current={r.id === chosen || undefined} onClick={() => onChoose(r.id)}
                    className="hover:bg-raised aria-[current]:bg-raised flex w-full items-baseline justify-between gap-2 rounded px-2 py-1.5 text-left">
                    <span className="min-w-0 break-words">{r.name}</span>
                    {r.questions > 0 && <span className="text-muted shrink-0 text-xs">{r.questions} open</span>}
                  </button>
                </li>
              ))}</ul>
            </section>
          );
        })}
        {!shown.length && <p className="text-muted px-2">No record matches.</p>}
      </div>
    </>
  );
}

const NATURE: Record<OpenQuestion["nature"], { title: string; meaning: string }> = {
  contradiction: { title: "Does not fit together", meaning: "Two records say different things." },
  overdue: { title: "A date has passed", meaning: "Something was allowed or promised until a day that is over." },
  missing: { title: "Not on record", meaning: "Nobody can tell from the records. That is not the same as a failure." },
};

function Overview({ summary, model, base, onOpen, onChanged }: { summary: RegisterSummary; model: GovernanceModel; base: string; onOpen: (id: string) => void; onChanged: () => void }) {
  const { organisation: bank, questions, counts } = summary;
  return (
    <>
      <header className="mb-6">
        <h1 className="text-xl font-semibold">Enterprise Register</h1>
        <p className="text-muted">What does {bank.name} have, who is responsible, what depends on what, and what does nobody know yet?</p>
        <p className="text-muted mt-1 text-xs">{bank.name} is fictional{bank.fixed_day && `. Its story stands still on ${day(bank.today)}, and every date is judged from that day`}.</p>
      </header>
      <Section title="On record">
        <div className="flex flex-wrap gap-x-8 gap-y-4">
          {model.kinds.map((k) => <Figure key={k.name} value={counts[k.name] ?? 0} label={k.plural.toLowerCase()} />)}
        </div>
      </Section>
      <Section title={count(questions.length, "open question")}>
        {!questions.length && <p>Every record has its owners, connections and evidence.</p>}
        <QuestionList questions={questions} onOpen={onOpen} />
      </Section>
      <Section title="Register something new">
        <NewRecordForm model={model} base={base} records={summary.records} onDone={(id) => { onChanged(); onOpen(id); }} />
      </Section>
    </>
  );
}

/** Open questions, sorted by what kind of question they are. */
export function QuestionList({ questions, onOpen }: { questions: OpenQuestion[]; onOpen: (id: string) => void }) {
  return (
    <>
      {(["contradiction", "overdue", "missing"] as const).map((nature) => {
        const mine = questions.filter((q) => q.nature === nature);
        return mine.length > 0 && (
          <div key={nature} className="mb-6 last:mb-0">
            <h3 className="font-medium">{NATURE[nature].title}</h3>
            <p className="text-muted mb-3 text-xs">{NATURE[nature].meaning}</p>
            <ul className="space-y-4">{mine.map((q) => (
              <li key={`${q.rule} ${q.record} ${q.what}`}>
                <button type="button" className="text-left font-medium underline-offset-3 hover:underline" onClick={() => onOpen(q.record)}>{q.name}</button>
                <span className="text-muted ml-2 text-xs">{words(q.kind)}</span>
                <QuestionText q={q} />
              </li>
            ))}</ul>
          </div>
        );
      })}
    </>
  );
}

export function QuestionText({ q }: { q: OpenQuestion }) {
  return (
    <div className="max-w-3xl">
      <p>{q.what}</p>
      <p className="text-muted">{q.why}</p>
      <p><span className="text-muted">Next: </span>{q.next}</p>
    </div>
  );
}
