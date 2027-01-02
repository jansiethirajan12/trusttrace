"use client";

import { useState } from "react";
import { Step, useDesk } from "./acting";
import { count, day } from "@/lib/format";
import type { AccessRequestRow, AccessReview, ReviewEntry } from "@/lib/types";

const QUIET = "text-muted hover:text-text text-xs underline underline-offset-3";

/** One request: what is asked for, what has been decided, and which step is missing, with the people who can take it. */
export function RequestCard({ q }: { q: AccessRequestRow }) {
  const [what, setWhat] = useState("");
  const { person, summary } = useDesk();
  const done = () => setWhat("");
  const me = summary.actors.find((a) => a.id === person)?.name;
  const mine = q.missing.some((s) => s.able.some((p) => p.id === person));
  const choices = [["approve", "Approve"], ["refuse", "Refuse"], ...(q.basis === "emergency" ? [] : [["withdraw", "Withdraw"]])];
  return (
    <div className="max-w-3xl">
      <p><span className="font-medium">{q.name}</span>: {q.what}{q.last_day && `, until ${day(q.last_day)}`} <span className="text-muted">({q.basis}, {q.status})</span></p>
      <p className="text-muted">{q.reason}. Asked for by {q.requested_by} on {day(q.made_on)}</p>
      {q.basis === "emergency" && q.status === "open" && <p>It started without an approval. What is missing is the judgement whether it was justified.</p>}
      <ul className="mt-1">
        {q.decisions.map((d) => <li key={d.step}>{d.person} {d.approve ? "approved" : "refused"} on {day(d.day)}: {d.reason} <span className="text-muted">({d.step})</span></li>)}
        {q.missing.map((s) => (
          <li key={s.step}><span className="text-muted">Missing: </span>{s.meaning}. <span className="text-muted">{s.why} </span>
            {s.able.length ? `Can be decided by ${s.able.map((p) => p.name).join(" or ")}` : <span className="text-danger">Nobody is left who may decide this</span>}</li>
        ))}
      </ul>
      {q.status === "open" && (
        <div className="mt-2 flex flex-wrap gap-3">{choices.map(([key, label]) => (
          <button key={key} type="button" className="button-quiet" aria-expanded={what === key} aria-label={`${label}: ${q.what} for ${q.name}`} onClick={() => setWhat(what === key ? "" : key!)}>{label}</button>
        ))}</div>
      )}
      {what === "withdraw" && <Step path={`/requests/${q.id}/withdrawal`} button="Withdraw this request" onDone={done}>
        {me && me !== q.requested_by && <p className="text-muted">Only {q.requested_by} can withdraw it. You act as {me}.</p>}</Step>}
      {(what === "approve" || what === "refuse") && (
        <Step path={`/requests/${q.id}/decisions`} body={{ approve: what === "approve" }} button={what === "approve" ? "Approve this step" : "Refuse the request"} onDone={done}>
          {me && !mine && <p className="text-muted">{me} cannot take one of the missing steps, so the server will refuse.</p>}
        </Step>
      )}
    </div>
  );
}

function Entry({ i }: { i: ReviewEntry }) {
  const [what, setWhat] = useState("");
  const open = i.keep === null && !i.ended;
  return (
    <li>
      <p><span className="font-medium">{i.name}</span>: {i.what} <span className="text-muted">{i.last_used ? `last used ${day(i.last_used)}` : "no use on record"}</span></p>
      {i.keep !== null && <p className="text-muted">{i.person} decided on {day(i.day!)}: {i.keep ? "keep" : "remove"}. {i.reason}</p>}
      {i.keep === null && i.ended && <p className="text-muted">It has ended in the meantime, so nothing is left to decide.</p>}
      {open && <>
        <p className="text-muted">No decision yet. {i.able.length ? `Can be decided by ${i.able.map((p) => p.name).join(" or ")}` : "Nobody is left who may decide this"}</p>
        <div className="mt-1 flex gap-3">{["keep", "remove"].map((k) => (
          <button key={k} type="button" className={QUIET} aria-expanded={what === k} aria-label={`${k}: ${i.what} of ${i.name}`} onClick={() => setWhat(what === k ? "" : k)}>{k}</button>
        ))}</div>
      </>}
      {what && open && <Step path={`/reviews/entries/${i.id}/decision`} body={{ keep: what === "keep" }} button={what === "keep" ? "Confirm this access" : "End this access today"} onDone={() => setWhat("")} />}
    </li>
  );
}

export function ReviewCard({ v }: { v: AccessReview }) {
  const { summary } = useDesk();
  const [closing, setClosing] = useState(false);
  const left = v.items.filter((i) => i.keep === null && !i.ended).length;
  const late = !v.closed_on && v.due < summary.organisation.today;
  return (
    <details className="max-w-3xl" open={!v.closed_on}>
      <summary className="cursor-pointer"><span className="font-medium">{v.name}</span> <span className="text-muted">
        {v.closed_on ? `closed on ${day(v.closed_on)}` : `due on ${day(v.due)}, ${count(left, "decision")} missing`}</span>{late && <span className="text-danger"> overdue</span>}</summary>
      <ul className="mt-3 space-y-3 pl-4">{v.items.map((i) => <Entry key={i.id} i={i} />)}</ul>
      {!v.closed_on && (
        <div className="mt-4 pl-4">
          <button type="button" className="button-quiet" aria-expanded={closing} disabled={left > 0} onClick={() => setClosing(!closing)}>Close this review</button>
          {left > 0 && <p className="text-muted mt-1 text-xs">It can be closed when every decision is made. A review with gaps says nothing about them.</p>}
          {closing && left === 0 && <Step path={`/reviews/${v.id}/close`} button="Close it" noReason />}
        </div>
      )}
    </details>
  );
}
