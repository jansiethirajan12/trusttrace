"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Figure, Problem, Section, Wait } from "../basics";
import { QuestionList } from "../register/register";
import { ActingAs, DeskProvider, useDesk } from "./acting";
import { JoinForm, NewReviewForm } from "./forms";
import { Person } from "./person";
import { RequestCard, ReviewCard } from "./requests";
import { count, day } from "@/lib/format";
import type { AccessIdentity, AccessSummary, Organisation } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export function AccessScreen() {
  const organisations = useApi<Organisation[]>("/governance/organisations");
  return (
    <Wait on={organisations}>{(all) => (all[0] ? <Access org={all[0].id} /> : (
      <div className="p-6">
        <h1 className="mb-2 text-xl font-semibold">Access Governance</h1>
        <p>No organisation is stored yet. Run this in the backend folder:</p>
        <pre className="bg-panel border-line mt-3 max-w-xl overflow-x-auto rounded border p-3 font-mono text-xs">python -m trusttrace.manage seed-bank</pre>
      </div>
    ))}</Wait>
  );
}

function Access({ org }: { org: string }) {
  const base = `/governance/${encodeURIComponent(org)}/access`;
  const summary = useApi<AccessSummary>(base);
  const router = useRouter(), here = usePathname(), chosen = useSearchParams().get("who");
  const open = (id: string | null) => router.push(id ? `${here}?who=${encodeURIComponent(id)}` : here);
  const [played, setPlayed] = useState("");
  const [round, setRound] = useState(0);
  const changed = () => { summary.reload(); setRound((r) => r + 1); };
  return (
    <Wait on={summary}>{(s) => (
      <DeskProvider value={{ base, summary: s, person: s.acting_as ?? played, choose: setPlayed, changed }}>
        <div className="flex h-full flex-col lg:flex-row">
          <aside aria-label="Identities" className="border-line flex max-h-72 shrink-0 flex-col border-b lg:max-h-none lg:w-72 lg:border-r lg:border-b-0">
            <Identities rows={s.identities} chosen={chosen} onChoose={open} />
          </aside>
          <div className="min-w-0 flex-1 overflow-y-auto p-6">
            <div className="max-w-5xl">
              {summary.error && <Problem>{summary.error}</Problem>}
              <div className="mb-6"><ActingAs /></div>
              {chosen ? <Person key={chosen} id={chosen} round={round} /> : <Overview onOpen={open} />}
            </div>
          </div>
        </div>
      </DeskProvider>
    )}</Wait>
  );
}

function Identities({ rows, chosen, onChoose }: { rows: AccessIdentity[]; chosen: string | null; onChoose: (id: string | null) => void }) {
  const [search, setSearch] = useState("");
  const wanted = search.trim().toLowerCase();
  const shown = rows.filter((r) => `${r.name} ${r.id} ${r.department ?? ""}`.toLowerCase().includes(wanted));
  const groups = [
    { title: "People", rows: shown.filter((r) => r.id.startsWith("human:")) }, { title: "Accounts, machines and agents", rows: shown.filter((r) => !r.id.startsWith("human:")) },
  ];
  return (
    <>
      <div className="space-y-2 p-3">
        <input type="search" className="field" aria-label="Find an identity" placeholder="Name or department" value={search} onChange={(e) => setSearch(e.target.value)} />
        {chosen && <button type="button" className="text-muted hover:text-text text-xs underline underline-offset-3" onClick={() => onChoose(null)}>Back to the overview</button>}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {groups.map((g) => g.rows.length > 0 && (
          <section key={g.title} aria-label={g.title} className="mb-3">
            <h2 className="text-muted px-2 py-1 text-xs">{g.title}</h2>
            <ul>{g.rows.map((r) => (
              <li key={r.id}>
                <button type="button" aria-current={r.id === chosen || undefined} onClick={() => onChoose(r.id)}
                  className="hover:bg-raised aria-[current]:bg-raised flex w-full items-baseline justify-between gap-2 rounded px-2 py-1.5 text-left">
                  <span className="min-w-0 break-words">{r.name}{r.status !== "active" && <span className="text-muted"> ({r.status})</span>}</span>
                  {r.questions > 0 && <span className="text-muted shrink-0 text-xs">{r.questions} open</span>}
                </button>
              </li>
            ))}</ul>
          </section>
        ))}
        {!shown.length && <p className="text-muted px-2">No identity matches.</p>}
      </div>
    </>
  );
}

function Overview({ onOpen }: { onOpen: (id: string) => void }) {
  const { summary: s } = useDesk();
  const bank = s.organisation, waiting = s.requests.filter((q) => q.status === "open"), p = s.policy;
  return (
    <>
      <header className="mb-6">
        <h1 className="text-xl font-semibold">Access Governance</h1>
        <p className="text-muted">Who can do what at {bank.name}, who agreed to it, and is it still needed?</p>
        <p className="text-muted mt-1 text-xs">{bank.name} is fictional{bank.fixed_day && `. Its story stands still on ${day(bank.today)}, and every date is judged from that day`}. Nothing here reaches a real system.</p>
      </header>
      <Section title="At a glance">
        <div className="flex flex-wrap gap-x-8 gap-y-4">
          <Figure value={s.identities.filter((x) => x.status === "active").length} label="active identities" />
          <Figure value={s.identities.filter((x) => x.privileged > 0).length} label="with far-reaching rights" />
          <Figure value={waiting.length} label="requests waiting" />
          <Figure value={s.reviews.filter((v) => !v.closed_on).length} label="reviews open" />
        </div>
      </Section>
      <Section title={`${count(s.questions.length, "thing does", "things do")} not fit`}>
        {!s.questions.length && <p>Every access on record is approved, needed and reviewed in time.</p>}
        <QuestionList questions={s.questions} onOpen={onOpen} />
      </Section>
      <Section title="Requests waiting for a decision">
        {!waiting.length && <p className="text-muted">Nothing is waiting.</p>}
        <ul className="space-y-5">{waiting.map((q) => <li key={q.id}><RequestCard q={q} /></li>)}</ul>
      </Section>
      <Section title="Access reviews">
        <div className="space-y-5">{s.reviews.map((v) => <ReviewCard key={v.id} v={v} />)}</div>
        <More label="Start a review">{(close) => <NewReviewForm onDone={close} />}</More>
      </Section>
      <Section title="Somebody new">
        <p className="text-muted">A new person is registered at once, but can do nothing until the access is approved.</p>
        <More label="Register a new person">{() => <JoinForm onDone={onOpen} />}</More>
      </Section>
      <Section title="The rules behind it">
        <p className="text-muted mb-3 max-w-3xl text-xs">Examples for a fictional bank, not a standard. Real limits are a decision of the bank.</p>
        <ul className="max-w-3xl list-disc space-y-1 pl-5">
          <li>Every access needs the agreement of its owner. Far-reaching access, and access that puts two separate duties in one hand, also needs a second person from {(p.second_line as string[]).join(" or ")}.</li>
          <li>Nobody decides about their own access or their own request.</li>
          <li>Access for a limited time ends by itself, after {String(p.longest_temporary)} days at the latest.</li>
          <li>Far-reaching access is confirmed every {String(p.privileged_review_days)} days, all other access every {String(p.review_days)} days.</li>
          {s.conflicts.map((c) => <li key={c.name}>{c.name}. {c.why}</li>)}
        </ul>
        <h3 className="mt-5 mb-2 font-medium">Roles</h3>
        <ul className="max-w-3xl space-y-2">{s.roles.map((r) => (
          <li key={r.id}>{r.name} <span className="text-muted">({r.department ?? "every department"}, owner {r.owner})</span>
            <p className="text-muted text-xs">{r.included.join(", ")}{r.eligible.length > 0 && `. For a limited time, on request: ${r.eligible.join(", ")}`}</p></li>
        ))}</ul>
      </Section>
    </>
  );
}

function More({ label, children }: { label: string; children: (close: () => void) => React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-4">
      <button type="button" className="button-quiet" aria-expanded={open} onClick={() => setOpen(!open)}>{label}</button>
      {open && children(() => setOpen(false))}
    </div>
  );
}
