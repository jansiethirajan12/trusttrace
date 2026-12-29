"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Figure, Id, Section, Wait } from "./basics";
import { Evidence } from "./evidence";
import { Record } from "./rehearsal/record";
import { count, moment, percent, words } from "@/lib/format";
import type { Issue, IssueDetails } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const ALL = "all";
const START = 12; // moments of the timeline shown at first

/** Every problem the rules found, each with its explanation, its evidence in order of time, and how sure it is. */
export function Investigations() {
  const router = useRouter();
  const path = usePathname();
  const params = useSearchParams();
  const identity = params.get("identity");
  const chosen = params.get("problem");
  const issues = useApi<Issue[]>(identity ? `/issues?identity=${encodeURIComponent(identity)}` : "/issues");
  const go = (problem: string | null, who: string | null) => {
    const query = new URLSearchParams();
    if (who) query.set("identity", who);
    if (problem) query.set("problem", problem);
    router.push(query.size ? `${path}?${query}` : path, { scroll: false });
  };
  return (
    <div className="flex h-full flex-col lg:flex-row">
      <aside aria-label="Problems" className="border-line flex max-h-80 shrink-0 flex-col border-b lg:max-h-none lg:w-80 lg:border-r lg:border-b-0">
        {identity && (
          <p className="border-line border-b p-3 text-xs">Only what affects <Id>{identity}</Id> <button type="button" className="underline" onClick={() => go(null, null)}>Show all</button></p>
        )}
        <Wait on={issues}>{(all) => <Problems all={all} chosen={chosen} onChoose={(id) => go(id, identity)} />}</Wait>
      </aside>
      <div className="min-w-0 flex-1 overflow-y-auto p-6">
        <header className="mb-6">
          <h1 className="text-xl font-semibold">Investigations</h1>
          <p className="text-muted">What is wrong, how do we know, how sure is that, and what does it touch?</p>
        </header>
        {chosen ? <div key={chosen} className="max-w-5xl"><Details id={chosen} /></div> : <p>Choose a problem from the list. The most serious ones come first.</p>}
      </div>
    </div>
  );
}

function Problems({ all, chosen, onChoose }: { all: Issue[]; chosen: string | null; onChoose: (id: string) => void }) {
  const [severity, setSeverity] = useState(ALL);
  const [rule, setRule] = useState(ALL);
  const [search, setSearch] = useState("");
  const wanted = search.trim().toLowerCase();
  const shown = all.filter((i) => (severity === ALL || i.severity === severity) && (rule === ALL || i.rule === rule)
    && `${i.title} ${i.detail} ${i.affected.join(" ")}`.toLowerCase().includes(wanted));
  return (
    <>
      <div className="space-y-2 p-3">
        <input type="search" className="field" aria-label="Find a problem" placeholder="Find a problem" value={search} onChange={(e) => setSearch(e.target.value)} />
        <div className="flex gap-2">
          <select className="field" aria-label="Severity" value={severity} onChange={(e) => setSeverity(e.target.value)}>
            <option value={ALL}>any severity</option>{["high", "medium", "low"].map((s) => <option key={s}>{s}</option>)}
          </select>
          <select className="field" aria-label="Rule" value={rule} onChange={(e) => setRule(e.target.value)}>
            <option value={ALL}>any rule</option>{[...new Set(all.map((i) => i.rule))].sort().map((r) => <option key={r} value={r}>{words(r)}</option>)}
          </select>
        </div>
        <p className="text-muted text-xs" role="status">{count(shown.length, "problem")}</p>
      </div>
      <ul className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {shown.map((i) => (
          <li key={i.id}>
            <button type="button" aria-current={i.id === chosen || undefined} onClick={() => onChoose(i.id)} className="hover:bg-raised aria-[current]:bg-raised block w-full rounded px-2 py-2 text-left">
              <span className="block">{i.title}</span>
              <Id>{i.identity}</Id><span className={`text-xs ${i.severity === "high" ? "text-danger" : "text-muted"}`}> {i.severity}, {percent(i.confidence)} sure</span>
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}

function Details({ id }: { id: string }) {
  const details = useApi<IssueDetails>(`/issues/${encodeURIComponent(id)}`);
  const [everything, setEverything] = useState(false);
  return (
    <Wait on={details}>{({ issue: i, affected, timeline, capabilities }) => {
      const who = affected.find((a) => a.is_identity);
      const moments = everything ? timeline : timeline.slice(0, START);
      return (
        <>
          <Section title={i.title}>
            <p className="mb-4 max-w-3xl"><Id>{i.identity}</Id>: {i.detail}.</p>
            <div className="flex flex-wrap items-start gap-10">
              <Figure value={i.severity} label="severity, by this prototype's own scale" alarming={i.severity === "high"} />
              <Figure value={percent(i.confidence)} label="confidence that this is really so" />
              <p className="text-muted max-w-md">{i.why}</p>
            </div>
          </Section>
          <Section title="Evidence, oldest first">
            <ol className="border-line space-y-3 border-l pl-4">
              {moments.map((m) => (
                <li key={m.record}><p className="text-muted text-xs">{moment(m.at)}, {m.kind} <Evidence ids={[m.record]} /></p><p className="break-words">{m.text}</p></li>
              ))}
            </ol>
            {moments.length < timeline.length && <button type="button" className="button-quiet mt-4" onClick={() => setEverything(true)}>Show {timeline.length - moments.length} more</button>}
          </Section>
          <Section title="What it affects">
            <ul className="space-y-1.5">
              {affected.map((a) => (
                <li key={a.id}><span className="text-muted">{words(a.type)}</span> <Id>{a.id}</Id>{" "}
                  {a.is_identity && <Link className="text-xs underline" href={`/authority?identity=${encodeURIComponent(a.id)}`}>Trace its authority</Link>}{" "}
                  <Link className="text-xs underline" href={`/?identity=${encodeURIComponent(a.id)}`}>Show on the map</Link></li>
              ))}
            </ul>
            <p className="mt-4">{capabilities.length ? <><span className="text-muted">The business depends on it through </span>{capabilities.map((c) => <span key={c} className="mr-3"><Id>{c}</Id></span>)}</>
              : <span className="text-muted">No business service on record depends on this.</span>}</p>
          </Section>
          {who && (
            <>
              <p className="text-muted mb-5">Recording covers everything known about <Id>{who.id}</Id>. The Evidence Room then offers it as a PDF or JSON report.</p>
              <Record id={who.id} />
            </>
          )}
        </>
      );
    }}</Wait>
  );
}
