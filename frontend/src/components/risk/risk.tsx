"use client";

import { useEffect, useRef, useState } from "react";
import { Step, useDesk } from "../access/acting";
import { useMayAct, ViewerNote } from "../account";
import { Id, Problem, Section, Wait } from "../basics";
import { Chain } from "../chain";
import { QuestionText } from "../register/register";
import { AssessForm, DoneForm, TreatForm } from "./forms";
import { Judged, Matrix, Ratings, Why } from "./rating";
import { state } from "./risks";
import { count, day, moment, words } from "@/lib/format";
import type { Named, RiskAction, RiskAssessment, RiskSummary, RiskTreatment, RiskView } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const names = (people: Named[]) => people.map((p) => p.name).join(" or ") || "nobody at the moment";

/** One risk from its cause to its closing: what it touches, how big it is and why, what was decided, and what is missing. */
export function Risk({ id, round }: { id: string; round: number }) {
  const { base, summary } = useDesk<RiskSummary>();
  const risk = useApi<RiskView>(`${base}/${encodeURIComponent(id)}`);
  const seen = useRef(round), { reload } = risk;
  useEffect(() => { // somebody took a step on this screen, so what is shown is out of date
    if (seen.current !== round) { seen.current = round; reload(); }
  }, [round, reload]);
  return (
    <Wait on={risk}>{(x) => {
      const method = x.current && summary.methods.find((m) => m.version === x.current!.method);
      const past = x.past_assessments.length + x.past_treatments.length;
      return (
        <>
          <header className="mb-6">
            <h1 className="text-xl font-semibold">{x.name}</h1>
            <p><Id>{x.id}</Id><span className="text-muted">, {words(x.category)}, {state(x)}</span></p>
            <p className="mt-2 max-w-3xl">{x.cause}. <span className="text-muted">So this could happen: </span>{x.event}. <span className="text-muted">Which would mean: </span>{x.impact}.</p>
            {x.source && <p className="text-muted text-xs">Noticed through {x.source}</p>}
            <p className="text-muted">{x.owner ? `${x.owner} answers for it.` : "Nobody is on record who answers for it."}</p>
          </header>
          {risk.error && <Problem>{risk.error}</Problem>}
          {x.open_questions.length > 0 && (
            <Section title={`${count(x.open_questions.length, "thing does", "things do")} not fit`}>
              <ul className="space-y-4">{x.open_questions.map((q) => <li key={q.rule + q.what}><QuestionText q={q} /></li>)}</ul>
            </Section>
          )}
          <Section title="How big it is">
            {!x.current && <p>Nobody has confirmed a rating yet. That does not mean that it is small.</p>}
            {x.current && (
              <div className="space-y-5">
                <Ratings r={x.current} limit={x.appetite} />
                {x.status.startsWith("accept") && <p>{x.status === "accepted" ? "It was accepted, not solved. It is as big as the rating says." : "Nobody accepts it any more, and it is as big as before."}</p>}
                {method && <Matrix m={method} a={x.current} />}
                <div><h3 className="mb-2 font-medium">What people judged</h3><Judged a={x.current} /></div>
                <div className="max-w-3xl"><h3 className="mb-2 font-medium">What the method calculated from it</h3><Why lines={x.current.why} /></div>
                <p className="text-muted text-xs">Judged by {x.current.person} on {day(x.current.day)}, confirmed by {x.current.decided_by} on {day(x.current.decided_on!)}: {x.current.decision_reason}. Version {x.current.method} of the method.</p>
              </div>
            )}
            {x.now && x.now.outdated.length > 0 && x.status !== "closed" && (
              <div className="border-inferred mt-5 max-w-3xl border-l-2 pl-3">
                <h3 className="font-medium">This rating is out of date</h3>
                <ul className="list-disc pl-5">{x.now.outdated.map((o) => <li key={o}>{o}</li>)}</ul>
                <p>{x.now.rating ? `The same judgements would give ${x.now.rating.residual} today. Nobody has confirmed that.` : "The scales have changed, so it cannot be calculated again without a new judgement."}</p>
              </div>
            )}
          </Section>
          {x.waiting && <Waiting a={x.waiting} able={x.confirmers} />}
          <Section title="What it would touch">
            <p>First {x.affects.map((a) => a.name).join(", ") || "nothing on record"}.</p>
            <ul className="mt-3 space-y-3">{x.reach.filter((r) => r.kind === "service").map((r) => (
              <li key={r.id}><div role="group" aria-label={`Route to ${r.name}`}>
                <p className="text-muted text-xs">{r.name}, a business service{!r.certain && ". The route rests on a guess"}</p>
                <Chain links={[{ id: "This risk" }, ...r.route.map((n) => ({ id: n }))]} dash={r.certain ? undefined : "6 4"} color={r.certain ? undefined : "var(--color-inferred)"} />
              </div></li>
            ))}</ul>
            <p className="text-muted mt-3 text-xs">Follows recorded connections. It shows what could be affected, not that anything has happened.</p>
          </Section>
          <Section title="Controls">
            {!x.controls.length && <p>No control is connected.</p>}
            <ul className="max-w-3xl space-y-3">{x.controls.map((c) => (
              <li key={c.id}><a className="decoration-muted underline underline-offset-3" href={`/register?record=${encodeURIComponent(c.id)}`}>{c.name}</a>{" "}
                <span className="text-muted">({c.nature}, {words(c.status)})</span>
                <p className="text-muted">{c.status === "proposed" ? "Only planned, so it lowers nothing yet" : c.standing === "evidence accepted" ? "Accepted evidence counts today" : c.standing === "no evidence" ? "Nothing on record shows whether it works" : "There is evidence, but none that counts today"}{c.evidence.length > 0 && `. ${c.evidence.join(", ")}`}</p></li>
            ))}</ul>
          </Section>
          <Section title="What was decided">
            {!x.treatment && !x.proposal && <p>{x.status === "closed" ? "Nothing applies any more." : "Nothing."}</p>}
            {x.treatment && <Treatment x={x} t={x.treatment} />}
            {x.proposal && <Proposal t={x.proposal} able={x.deciders} />}
          </Section>
          {x.advice.length > 0 && (
            <Section title="What could help">
              <ul className="max-w-3xl list-disc space-y-1 pl-5">{x.advice.map((a) => <li key={a.what}>{a.what.replace(/\.?$/, ".")}{a.would_give && <span className="text-muted"> If it is shown to work, the method would give {a.would_give}.</span>}</li>)}</ul>
              <p className="text-muted mt-3 text-xs">Suggestions from fixed rules. None of them changes a rating, and nobody is bound by them.</p>
            </Section>
          )}
          <Section title="Take a step"><Steps x={x} /></Section>
          {past > 0 && (
            <Section title="Earlier ratings and decisions">
              <ul className="max-w-3xl space-y-2">
                {x.past_assessments.map((a) => <li key={`a${a.id}`}><details><summary className="cursor-pointer">{day(a.day)}: rated {a.residual} by {a.person} <span className="text-muted">({a.confirmed ? "confirmed" : "rejected"} by {a.decided_by})</span></summary>
                  <div className="mt-2 space-y-3 pl-4"><Judged a={a} /><Why lines={a.why} /><p className="text-muted">{a.decision_reason}</p></div></details></li>)}
                {x.past_treatments.map((t) => <li key={`t${t.id}`}>{day(t.proposed_on)}: {t.kind}, {t.plan}. <span className="text-muted">{t.ended_because} on {day(t.ended_on!)}</span></li>)}
              </ul>
            </Section>
          )}
          <Section title="History">
            <ol className="max-w-3xl space-y-2">{x.history.map((h, i) => (
              <li key={i}>{h.action} <span className="text-muted">by {typeof h.after.person === "string" ? `${summary.actors.find((a) => a.id === h.after.person)?.name ?? h.after.person}, login ${h.by}` : h.by}, {moment(h.at)}. {h.reason}</span></li>
            ))}</ol>
          </Section>
        </>
      );
    }}</Wait>
  );
}

/** Yes or no by somebody who may say it, always with a reason. */
function Decide({ path, yes, no, able, about }: { path: string; yes: string; no: string; able: Named[]; about: string }) {
  const [what, setWhat] = useState("");
  const { person, summary } = useDesk<RiskSummary>();
  const me = summary.actors.find((a) => a.id === person)?.name;
  return (
    <div className="mt-3">
      <p>{able.length ? `Can be decided by ${names(able)}.` : <span className="text-danger">Nobody is left who may decide this.</span>}</p>
      <div className="mt-2 flex flex-wrap gap-3">{[["yes", yes], ["no", no]].map(([key, label]) => (
        <button key={key} type="button" className="button-quiet" aria-expanded={what === key} aria-label={`${label}: ${about}`} onClick={() => setWhat(what === key ? "" : key!)}>{label}</button>
      ))}</div>
      {what && (
        <Step key={what} path={path} body={{ agree: what === "yes" }} button={what === "yes" ? `${yes} it` : `${no} it`} onDone={() => setWhat("")}>
          {me && !able.some((p) => p.id === person) && <p className="text-muted">{me} may not decide this, so the server will refuse.</p>}
        </Step>
      )}
    </div>
  );
}

function Waiting({ a, able }: { a: RiskAssessment; able: Named[] }) {
  return (
    <Section title="A new rating waits to be confirmed">
      <div className="space-y-4">
        <Ratings r={a} />
        <Judged a={a} />
        <div className="max-w-3xl"><Why lines={a.why} /></div>
      </div>
      <p className="text-muted mt-3">Handed in by {a.person} on {day(a.day)}. It does not count until somebody else agrees.</p>
      <Decide path={`/assessments/${a.id}/decision`} yes="Confirm" no="Reject" able={able} about="the new rating" />
    </Section>
  );
}

function Actions({ x, t }: { x?: RiskView; t: RiskTreatment }) {
  return <ol className="mt-3 list-decimal space-y-3 pl-5">{t.actions.map((a) => <ActionItem key={a.id} a={a} x={x} />)}</ol>;
}

function ActionItem({ a, x }: { a: RiskAction; x?: RiskView }) {
  const [open, setOpen] = useState(false);
  const mayAct = useMayAct();
  return (
    <li>{a.what} <span className="text-muted">({a.owner}, {a.done_on ? `done on ${day(a.done_on)} by ${a.done_by}: ${a.note}${a.evidence ? `. Evidence: ${a.evidence}` : ""}` : `due on ${day(a.due)}`})</span>
      {a.late && <span className="text-danger"> overdue</span>}
      {x && !a.done_on && mayAct && <button type="button" className="text-muted hover:text-text ml-3 text-xs underline underline-offset-3" aria-expanded={open} aria-label={`Done: ${a.what}`} onClick={() => setOpen(!open)}>done</button>}
      {x && open && !a.done_on && <DoneForm x={x} a={a} onDone={() => setOpen(false)} />}
    </li>
  );
}

const DECIDED: Record<string, string> = { reduce: "It will be reduced", avoid: "It will be avoided", transfer: "Somebody else will carry the loss", accept: "It was accepted for a limited time" };

function Treatment({ x, t }: { x: RiskView; t: RiskTreatment }) {
  return (
    <div className="max-w-3xl">
      <p className="font-medium">{DECIDED[t.kind]}{t.until && `, until ${day(t.until)}`}</p>
      <p>{t.plan}</p>
      <p className="text-muted">Proposed by {t.proposed_by}, agreed by {t.decided_by} on {day(t.decided_on!)} when it was rated {t.rating}: {t.decision_reason}</p>
      {t.actions.length > 0 && <Actions x={x} t={t} />}
    </div>
  );
}

function Proposal({ t, able }: { t: RiskTreatment; able: Named[] }) {
  return (
    <div className="border-line mt-5 max-w-3xl border-l-2 pl-3">
      <p className="font-medium">Proposed: {t.kind} it{t.until && `, until ${day(t.until)}`}</p>
      <p>{t.plan}</p>
      <p className="text-muted">By {t.proposed_by} on {day(t.proposed_on)}. What was agreed before applies until this is decided.</p>
      {t.actions.length > 0 && <Actions t={t} />}
      <Decide path={`/treatments/${t.id}/decision`} yes="Agree to" no="Refuse" able={able} about="the proposal" />
    </div>
  );
}

function Steps({ x }: { x: RiskView }) {
  const [what, setWhat] = useState("");
  const mayAct = useMayAct();
  if (!mayAct) return <ViewerNote />;
  const done = () => setWhat("");
  const closed = x.status === "closed";
  const choices: [string, string, boolean][] = closed ? [["assess", "Assess it again", !x.waiting]] : [
    ["assess", x.current ? "Assess it again" : "Assess it", !x.waiting], ["treat", "Propose what to do", Boolean(x.current && !x.proposal)], ["close", "Close it", !x.obstacles.length],
  ];
  return (
    <>
      {closed && <p className="mb-3">It is closed. If something has changed, assess it again. As soon as the new rating is confirmed, the risk is open again.</p>}
      <div className="flex flex-wrap gap-3">{choices.map(([key, label, possible]) => (
        <button key={key} type="button" className="button-quiet" disabled={!possible} aria-expanded={what === key} onClick={() => setWhat(what === key ? "" : key)}>{label}</button>
      ))}</div>
      {what === "assess" && !x.waiting && <AssessForm x={x} onDone={done} />}
      {what === "treat" && x.current && !x.proposal && <TreatForm x={x} onDone={done} />}
      {what === "close" && !x.obstacles.length && (
        <Step path={`/${encodeURIComponent(x.id)}/close`} button="Close this risk" onDone={done}>
          <p className="text-muted">Takes somebody from security or risk who did not rate it, own it or work on it: {names(x.closers)}.</p></Step>
      )}
      {!closed && x.obstacles.length > 0 && (
        <div className="mt-4 max-w-3xl"><p className="text-muted">It cannot be closed yet:</p>
          <ul className="text-muted list-disc pl-5">{x.obstacles.map((o) => <li key={o}>{o}</li>)}</ul></div>
      )}
    </>
  );
}
