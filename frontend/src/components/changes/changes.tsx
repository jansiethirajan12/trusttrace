"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ViewerNote, useMayAct } from "../account";
import { Problem, Section, Wait } from "../basics";
import { AssessmentView, Verdict } from "./assessment-view";
import { PlanForm } from "./plan-form";
import { Together } from "./together";
import { day } from "@/lib/format";
import type { Assessment, ProjectRow } from "@/lib/types";
import { useAction, useApi } from "@/lib/use-api";

const OWN = "own", ALL = "together";

export function ChangeScreen() {
  const router = useRouter();
  const chosen = useSearchParams().get("project");
  const projects = useApi<ProjectRow[]>("/projects");
  const choose = (id: string) => router.push(`/changes?project=${encodeURIComponent(id)}`, { scroll: false });
  const row = "hover:bg-raised aria-[current]:bg-raised block w-full rounded px-3 py-2 text-left";
  return (
    <div className="flex h-full flex-col lg:flex-row">
      <aside aria-label="Planned changes" className="border-line max-h-72 shrink-0 overflow-y-auto border-b p-2 lg:max-h-none lg:w-72 lg:border-r lg:border-b-0">
        <Wait on={projects}>{(rows) => (
          <ul>
            {rows.map((p) => (
              <li key={p.id}><button type="button" className={row} aria-current={p.id === chosen || undefined} onClick={() => choose(p.id)}>
                {p.name}<span className="block text-xs"><Verdict verdict={p.verdict} /> <span className="text-muted">live on {day(p.go_live)}</span></span>
              </button></li>
            ))}
          </ul>
        )}</Wait>
        <button type="button" className={`${row} border-line mt-2 border`} aria-current={chosen === OWN || undefined} onClick={() => choose(OWN)}>Assess your own plan</button>
        <button type="button" className={`${row} border-line mt-2 border`} aria-current={chosen === ALL || undefined} onClick={() => choose(ALL)}>Assess several together</button>
      </aside>
      <div className="min-w-0 flex-1 overflow-y-auto p-6">
        <header className="mb-6">
          <h1 className="text-xl font-semibold">Security Change Lab</h1>
          <p className="text-muted">What would a planned change open up, before it is live?</p>
        </header>
        <div className="max-w-5xl">
          {chosen === OWN ? <PlanForm /> : chosen === ALL ? <Wait on={projects}>{(rows) => <Together projects={rows} />}</Wait> : chosen ? <Stored key={chosen} id={chosen} summary={projects.data?.find((p) => p.id === chosen)?.summary} />
            : <p>Choose a planned project from the list, describe your own, or see what several of them do together.</p>}
        </div>
      </div>
    </div>
  );
}

function Stored({ id, summary }: { id: string; summary?: string }) {
  const path = `/projects/${encodeURIComponent(id)}/assessment`;
  const assessment = useApi<Assessment>(path);
  const record = useAction<{ seq: number }>();
  const mayAct = useMayAct();
  return (
    <Wait on={assessment}>{(a) => (
      <>
        {summary && <p className="mb-5 max-w-2xl">{summary}</p>}
        <AssessmentView a={a} />
        <Section title="Keep the proof">
          {record.data ? <p role="status">Recorded as entry {record.data.seq}. <Link className="underline" href={`/evidence?entry=${record.data.seq}`}>Open it in the Evidence Room</Link></p>
            : <button type="button" className="button-quiet" disabled={!mayAct || record.busy} onClick={() => record.run(path)}>{record.busy ? "Recording…" : "Record this assessment"}</button>}
          <ViewerNote />
          {record.error && <Problem>{record.error}</Problem>}
        </Section>
      </>
    )}</Wait>
  );
}
