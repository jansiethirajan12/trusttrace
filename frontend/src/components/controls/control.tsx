"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { Decide, names, Past, Step, useDesk } from "../access/acting";
import { useMayAct, ViewerNote } from "../account";
import { Id, Problem, Section, Wait } from "../basics";
import { QuestionText } from "../register/register";
import { AskForm, Concluded, DesignForm, IssueForm, OperationForm, ReviewForm, SubmitForm } from "./forms";
import { download } from "@/lib/api";
import { count, day, words } from "@/lib/format";
import type { ControlEvidence, ControlIssue, ControlSummary, ControlTest, ControlView, Submission } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const at = (id: string) => encodeURIComponent(id);

/** One control: two separate conclusions with their reasons, and the evidence, tests and deficiencies behind them. */
export function Control({ id, round }: { id: string; round: number }) {
  const { base } = useDesk<ControlSummary>();
  const control = useApi<ControlView>(`${base}/${at(id)}`);
  const seen = useRef(round), { reload } = control;
  useEffect(() => { // somebody took a step on this screen, so what is shown is out of date
    if (seen.current !== round) { seen.current = round; reload(); }
  }, [round, reload]);
  return (
    <Wait on={control}>{(x) => {
      const waiting = x.tests.filter((t) => t.confirmed === null), done = x.tests.filter((t) => t.confirmed !== null);
      return (
        <>
          <header className="mb-6">
            <h1 className="text-xl font-semibold">{x.name}</h1>
            <p><Id>{x.id}</Id><span className="text-muted">, {words(x.status)}, {x.nature}, done {x.frequency === "per-event" ? "for each event" : words(x.frequency)}</span></p>
            <p className="mt-2 max-w-3xl">{x.objective}</p>
            <p className="text-muted">{x.owner ? `${x.owner} answers for it.` : "Nobody is on record who answers for it."}</p>
          </header>
          {control.error && <Problem>{control.error}</Problem>}
          {x.open_questions.length > 0 && (
            <Section title={`${count(x.open_questions.length, "thing does", "things do")} not fit`}>
              <ul className="space-y-4">{x.open_questions.map((q) => <li key={q.rule + q.what}><QuestionText q={q} /></li>)}</ul>
            </Section>
          )}
          <Section title="What can be said about it today">
            <div className="grid max-w-4xl gap-6 md:grid-cols-2">
              <div role="group" aria-label="Design"><h3 className="text-muted mb-1">Design: is it the right control?</h3><Concluded c={x.design} /></div>
              <div role="group" aria-label="Operation"><h3 className="text-muted mb-1">Operation: does it work?</h3><Concluded c={x.operation} /></div>
            </div>
            <p className="mt-4 max-w-3xl">{x.counts ? "Both are shown, so a risk may be rated lower because of it." : x.operation.code === "failed" ? "It was shown not to work, so no risk may be rated lower because of it." : "Not both are shown, so no risk may be rated lower because of it. That does not mean that it fails."}</p>
          </Section>
          {waiting.map((t) => (
            <Section key={t.id} title={`A test of the ${t.aspect} waits to be confirmed`}>
              <Test t={t} />
              <p className="text-muted mt-3">Handed in by {t.person} on {day(t.day)}. It does not count until somebody else agrees.</p>
              <Decide path={`/tests/${t.id}/decision`} yes="Confirm" no="Reject" able={t.able} about={`the test of the ${t.aspect}`} />
            </Section>
          ))}
          <Section title="Evidence">
            <p className="text-muted mb-3 max-w-3xl">Wanted: {x.evidence_needed}</p>
            {!x.evidence.length && <p>None is on record.</p>}
            <ul className="max-w-3xl space-y-5">{x.evidence.map((e) => <Evidence key={e.id} e={e} />)}</ul>
          </Section>
          <Section title="Deficiencies">
            {!x.issues.length && <p>No issue is connected.</p>}
            <ul className="max-w-3xl space-y-5">{x.issues.map((i) => <Issue key={i.id} i={i} />)}</ul>
          </Section>
          <Section title="What it is for">
            <dl className="grid max-w-3xl gap-x-6 gap-y-2 sm:grid-cols-[10rem_1fr]">
              <dt className="text-muted">Reduces</dt><dd>{x.risks.length ? x.risks.map((r) => <a key={r.id} className="decoration-muted mr-3 underline underline-offset-3" href={`/risk?risk=${at(r.id)}`}>{r.name}</a>) : "No risk is connected"}</dd>
              <dt className="text-muted">Covers</dt><dd>{x.applications.map((a) => a.name).join(", ") || "No application is connected"}</dd>
              <dt className="text-muted">Is done for</dt><dd>{x.scope ?? "Nobody has written it down"}</dd>
              <dt className="text-muted">Is tested by</dt><dd>{x.testing ?? "Nobody has written it down"}</dd>
            </dl>
          </Section>
          <Section title="Take a step"><Steps x={x} /></Section>
          {done.length > 0 && (
            <Section title="Tests">
              <ul className="max-w-3xl space-y-3">{done.map((t) => (
                <li key={t.id}><details><summary className="cursor-pointer">{day(t.day)}: {t.aspect}, {t.confirmed ? t.says.says : "rejected"} <span className="text-muted">({t.person}, {t.confirmed ? "confirmed" : "rejected"} by {t.decided_by})</span></summary>
                  <div className="mt-2 pl-4"><Test t={t} /><p className="text-muted mt-2">{t.decided_by} on {day(t.decided_on!)}: {t.decision_reason}</p></div></details>
                  {t.deficient && !t.issue && <Opener label="Raise an issue" about={`the ${t.aspect} test of ${day(t.day)}`}>{(close) => <IssueForm t={t} onDone={close} />}</Opener>}</li>
              ))}</ul>
            </Section>
          )}
          <Past entries={x.history} />
        </>
      );
    }}</Wait>
  );
}

/** A button that opens one form below itself. Somebody who may only look does not see it. */
function Opener({ label, about, children }: { label: string; about: string; children: (close: () => void) => ReactNode }) {
  const [open, setOpen] = useState(false);
  if (!useMayAct()) return null;
  return (
    <div className="mt-2">
      <button type="button" className="button-quiet" aria-expanded={open} aria-label={`${label}: ${about}`} onClick={() => setOpen(!open)}>{label}</button>
      {open && children(() => setOpen(false))}
    </div>
  );
}

function Test({ t }: { t: ControlTest }) {
  return (
    <div className="max-w-3xl space-y-3">
      <p><span className="text-muted">{words(t.way)}: </span>{t.procedure}. <span className="text-muted">Found: </span>{t.finding}.</p>
      {t.answers.length > 0 && (
        <ul className="space-y-1">{t.answers.map((a) => <li key={a.question}><span className="text-muted">{a.question}</span> {a.answer === "unknown" ? "Nobody knows" : a.answer === "yes" ? "Yes" : <strong>No</strong>}. {a.reason}.</li>)}</ul>
      )}
      {t.evidence.length > 0 && <p><span className="text-muted">With: </span>{t.evidence.map((e) => e.name).join(", ")}</p>}
      <div className="border-line border-l-2 pl-3"><p className="text-muted text-xs">What this test alone says today</p><Concluded c={t.says} /></div>
    </div>
  );
}

function FileLink({ s }: { s: Submission }) {
  const { base } = useDesk();
  const [problem, setProblem] = useState("");
  return (
    <>
      <button type="button" className="decoration-muted underline underline-offset-3" onClick={() => { setProblem(""); download(`${base}/submissions/${s.id}/file`, s.file_name!).catch((e: Error) => setProblem(e.message)); }}>{s.file_name}</button>
      <span className="text-muted"> ({Math.ceil(s.file_size! / 1000)} kB, fingerprint {s.sha256!.slice(0, 12)})</span>
      {problem && <Problem>{problem}</Problem>}
    </>
  );
}

function Evidence({ e }: { e: ControlEvidence }) {
  return (
    <li>
      <p><span className="font-medium">{e.name}</span> <span className="text-muted">({words(e.status)}{e.owner && `, from ${e.owner}`})</span>{e.late && <span className="text-danger"> overdue since {day(e.due!)}</span>}</p>
      <p>{e.description}</p>
      <p className="text-muted">{e.period_start && e.period_end ? `About ${day(e.period_start)} to ${day(e.period_end)}` : "Nobody has said which period it is about"}{e.status === "accepted" && e.valid_until && `. Counts until ${day(e.valid_until)}`}{e.status === "expired" && ". It no longer counts"}{e.remark && `. ${e.remark}`}</p>
      {e.submissions.length > 0 && (
        <ul className="text-muted mt-1 list-disc pl-5">{e.submissions.map((s) => (
          <li key={s.id}>{day(s.day)}, {s.person}: {s.content}. {s.file_name && <FileLink s={s} />}{s.reference && ` Original: ${s.reference}.`}{s.outcome && ` ${words(s.outcome)} by ${s.decided_by} on ${day(s.decided_on!)}.`}</li>
        ))}</ul>
      )}
      {e.may_submit.length > 0 && <Opener label="Hand in" about={e.name}>{(close) => <><p className="text-muted mt-2">Expected from {names(e.may_submit)}.</p><SubmitForm e={e} onDone={close} /></>}</Opener>}
      {(e.status === "submitted" || e.status === "under-review") && <p className="text-muted mt-2">Can be reviewed by {names(e.may_review)}.</p>}
      {e.status === "submitted" && <Opener label="Start the review" about={e.name}>{(close) => <Step path={`/evidence/${at(e.id)}/take`} button="Say that you are looking at it" onDone={close} />}</Opener>}
      {e.may_review.length > 0 && <Opener label="Decide" about={e.name}>{(close) => <ReviewForm e={e} onDone={close} />}</Opener>}
    </li>
  );
}

function Issue({ i }: { i: ControlIssue }) {
  const closed = i.status === "closed";
  return (
    <li>
      <p><span className="font-medium">{i.name}</span> <span className="text-muted">({words(i.status)}, {i.severity}{i.owner && `, ${i.owner}`}{i.due && !closed && `, due on ${day(i.due)}`})</span>{i.late && <span className="text-danger"> overdue</span>}</p>
      <p>{i.description}</p>
      {i.repaired && <p className="text-muted">{i.repaired_by} said on {day(i.repaired_on!)}: {i.repaired}</p>}
      {i.may_repair.length > 0 && <Opener label="Say that it was put right" about={i.name}>{(close) => (
        <Step path={`/issues/${at(i.id)}/repair`} button="Put right" onDone={close}><p className="text-muted">Possible for {names(i.may_repair)}. Describe below what was done. The issue stays open until a later test shows it.</p></Step>)}</Opener>}
      {i.status === "awaiting-validation" && (i.obstacles.length
        ? <div className="mt-1"><p className="text-muted">It cannot be closed yet:</p><ul className="text-muted list-disc pl-5">{i.obstacles.map((o) => <li key={o}>{o}</li>)}</ul></div>
        : <Opener label="Close it" about={i.name}>{(close) => <Step path={`/issues/${at(i.id)}/close`} button="Close this issue" onDone={close}><p className="text-muted">Possible for {names(i.closers)}.</p></Step>}</Opener>)}
    </li>
  );
}

function Steps({ x }: { x: ControlView }) {
  const [what, setWhat] = useState("");
  const mayAct = useMayAct();
  if (!mayAct) return <ViewerNote />;
  if (x.status === "retired") return <p>It is retired. Nothing more can be done with it.</p>;
  const open = (aspect: string) => !x.tests.some((t) => t.aspect === aspect && t.confirmed === null);
  const choices: [string, string, boolean][] = [
    ["design", "Test the design", open("design")],
    ...(x.status === "in-operation" ? [["operation", "Test the operation", open("operation")] as [string, string, boolean]] : []),
    ["ask", "Ask for evidence", true],
    ...(x.status === "proposed" ? [["start", "Put it into operation", x.design.good] as [string, string, boolean]] : []),
    ["retire", "Retire it", true],
  ];
  const done = () => setWhat("");
  return (
    <>
      <div className="flex flex-wrap gap-3">{choices.map(([key, label, possible]) => (
        <button key={key} type="button" className="button-quiet" disabled={!possible} aria-expanded={what === key} onClick={() => setWhat(what === key ? "" : key)}>{label}</button>
      ))}</div>
      {x.status === "proposed" && !x.design.good && <p className="text-muted mt-3">It can be put into operation when its design is shown to be good.</p>}
      {what === "design" && open("design") && <DesignForm x={x} onDone={done} />}
      {what === "operation" && open("operation") && <OperationForm x={x} onDone={done} />}
      {what === "ask" && <AskForm x={x} onDone={done} />}
      {(what === "start" || what === "retire") && (
        <Step key={what} path={`/${at(x.id)}/${what}`} button={what === "start" ? "Put this control into operation" : "Retire this control"} onDone={done}>
          <p className="text-muted">Possible for {names(x.switchers)}. {what === "start" ? "It lowers a risk only after its operation was tested." : "This cannot be undone. Ratings that rest on it become out of date."}</p>
        </Step>
      )}
    </>
  );
}
