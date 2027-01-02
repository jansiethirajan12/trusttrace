"use client";

import { useEffect, useRef, useState } from "react";
import { useMayAct, ViewerNote } from "../account";
import { Id, Problem, Section, Wait } from "../basics";
import { Chain } from "../chain";
import { QuestionText } from "../register/register";
import { Step, useDesk } from "./acting";
import { AskForm } from "./forms";
import { Planner } from "./plan";
import { RequestCard } from "./requests";
import { count, day, words } from "@/lib/format";
import type { AccessRight, AccessView } from "@/lib/types";
import { useApi } from "@/lib/use-api";

/** One identity: what it holds, what it can really do and through whom, and what was decided about it. */
export function Person({ id, round }: { id: string; round: number }) {
  const { base } = useDesk();
  const person = useApi<AccessView>(`${base}/identities/${encodeURIComponent(id)}`);
  const seen = useRef(round), { reload } = person;
  useEffect(() => { // somebody took a step on this screen, so what is shown is out of date
    if (seen.current !== round) { seen.current = round; reload(); }
  }, [round, reload]);
  return (
    <Wait on={person}>{(x) => {
      const routes = x.can.filter((c) => c.through.length > 1);
      return (
        <>
          <header className="mb-6">
            <h1 className="text-xl font-semibold">{x.name}</h1>
            <p><Id>{x.id}</Id><span className="text-muted">, {words(x.type)}, {x.status}</span></p>
            <p className="text-muted">{x.purpose}</p>
          </header>
          {person.error && <Problem>{person.error}</Problem>}
          <Section title="Profile">
            <dl className="grid max-w-3xl gap-x-6 gap-y-1 sm:grid-cols-[12rem_1fr]">
              <dt className="text-muted">Department</dt><dd>{x.department ?? "not on record"}</dd>
              {x.type === "employee" || x.type === "contractor" || x.type === "third-party"
                ? <><dt className="text-muted">Line manager</dt><dd>{x.manager ?? "not on record"}</dd></>
                : <><dt className="text-muted">Answers for it</dt><dd>{x.owner ?? "nobody is on record"}</dd></>}
              <dt className="text-muted">Last use of any access</dt><dd>{x.last_used ? day(x.last_used) : "not on record"}</dd>
            </dl>
          </Section>
          {x.questions.length > 0 && (
            <Section title={`${count(x.questions.length, "thing does", "things do")} not fit`}>
              <ul className="space-y-4">{x.questions.map((q) => <li key={q.rule + q.what}><QuestionText q={q} /></li>)}</ul>
            </Section>
          )}
          <Section title="Access on record">
            {!x.access.length && <p className="text-muted">It holds no role and no permission of its own.</p>}
            <ul className="space-y-4">{x.access.map((a) => <Right key={a.id} a={a} />)}</ul>
          </Section>
          <Section title="What it can really do today">
            {!x.can.length && <p>Nothing.</p>}
            {x.can.length > 0 && (
              <ul className="space-y-1">{x.can.map((c) => (
                <li key={c.application + c.permission}>{c.permission} <span className="text-muted">({c.application}{c.privileged && ", far-reaching"}{c.through.length > 1 && `, through ${c.through[0]}`})</span></li>
              ))}</ul>
            )}
            {routes.map((c) => (
              <div key={c.permission} className="mt-4" role="group" aria-label={`Route of: ${c.permission}`}>
                <p className="text-muted text-xs">{c.permission}</p>
                <Chain links={c.through.map((name) => ({ id: name }))} />
              </div>
            ))}
            {x.conflicts.map((c) => (
              <div key={c.name} className="border-danger mt-4 max-w-3xl border-l-2 pl-3">
                <p className="font-medium">{c.name}</p>
                <p>{c.first.join(", ")} and {c.second.join(", ")} are in one hand. {c.why}</p>
              </div>
            ))}
          </Section>
          {x.passed.length > 0 && (
            <Section title="Passed on">
              <ul className="space-y-2">{x.passed.map((p) => <PassedOn key={p.id} p={p} />)}</ul>
            </Section>
          )}
          {x.requests.length > 0 && <Section title="Requests"><ul className="space-y-5">{x.requests.map((q) => <li key={q.id}><RequestCard q={q} /></li>)}</ul></Section>}
          {x.reviews.length > 0 && (
            <Section title="Reviews">
              <ul className="space-y-1">{x.reviews.map((i) => (
                <li key={i.id}>{i.what}: {i.keep === null ? <span className="text-muted">no decision on record</span> : <>{i.keep ? "keep" : "remove"} <span className="text-muted">({i.person}, {day(i.day!)}: {i.reason})</span></>}</li>
              ))}</ul>
            </Section>
          )}
          {x.related.length > 0 && (
            <Section title="Risks, controls and issues around it">
              <p className="text-muted mb-2 text-xs">On record for this identity or for an application it can use. Open them in the Enterprise Register.</p>
              <ul className="flex flex-wrap gap-x-4 gap-y-1">{x.related.map((r) => (
                <li key={r.id}><a className="decoration-muted underline underline-offset-3" href={`/register?record=${encodeURIComponent(r.id)}`}>{r.name}</a></li>
              ))}</ul>
            </Section>
          )}
          {x.status === "active" && <Section title="Ask for access"><AskForm key={x.id + round} x={x} /></Section>}
          {(x.status === "active" || x.access.some((a) => a.active)) && <Section title="Plan a change"><Planner x={x} /></Section>}
        </>
      );
    }}</Wait>
  );
}

function PassedOn({ p }: { p: AccessView["passed"][number] }) {
  const [ending, setEnding] = useState(false);
  const mayAct = useMayAct();
  return (
    <li>{p.giver} lets {p.receiver} {p.permission.toLowerCase()} <span className="text-muted">since {day(p.since)}{!p.works && ", but it has ended or no longer works"}. {p.reason}</span>
      {p.works && mayAct && <button type="button" className="text-muted hover:text-text ml-3 text-xs underline underline-offset-3" aria-expanded={ending} aria-label={`Take back: ${p.permission}`} onClick={() => setEnding(!ending)}>take back</button>}
      {ending && p.works && <Step path={`/passed/${p.id}/end`} button="Take this back today" onDone={() => setEnding(false)}>
        <p className="text-muted">{p.giver} keeps it. {p.receiver} loses it at once.</p></Step>}
    </li>
  );
}

function Right({ a }: { a: AccessRight }) {
  const [ending, setEnding] = useState(false);
  const { summary } = useDesk();
  const mayAct = useMayAct();
  const late = a.active && a.basis === "standing" && a.review_due < summary.organisation.today;
  return (
    <li className="max-w-3xl">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <span className={a.active ? "font-medium" : "text-muted line-through"}>{a.what}</span>
        <span className="text-muted">{a.role ? "role" : "single permission"}, {a.basis}, {a.active ? `since ${day(a.since)}` : `${day(a.since)} to ${day(a.last_day ?? a.since)}`}{a.active && a.last_day && `, last day ${day(a.last_day)}`}</span>
        {a.active && mayAct && <button type="button" className="text-muted hover:text-text text-xs underline underline-offset-3" aria-expanded={ending} aria-label={`End: ${a.what}`} onClick={() => setEnding(!ending)}>end</button>}
      </div>
      {a.role && <p>{a.permissions.join(", ")}</p>}
      <p className="text-muted text-xs">
        {a.reason}. {a.approved_by ? `Approved by ${a.approved_by}` : "No approval on record"}. {a.last_used ? `Last used ${day(a.last_used)}` : "No use on record"}.{" "}
        {a.confirmed_on ? `Confirmed ${day(a.confirmed_on)}` : "Not confirmed since it was given"}{a.active && a.basis === "standing" && <>, {late ? <span className="text-danger">review overdue since {day(a.review_due)}</span> : `next review by ${day(a.review_due)}`}</>}
      </p>
      {ending && <Step path={`/rights/${a.id}/end`} button="End this access today" onDone={() => setEnding(false)} />}
      {ending && <ViewerNote />}
    </li>
  );
}
