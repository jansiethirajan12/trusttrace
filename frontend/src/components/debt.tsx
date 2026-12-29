"use client";

import Link from "next/link";
import { Figure, Id, Section, Wait } from "./basics";
import { HistoryChart } from "./drift/history-chart";
import { Evidence } from "./evidence";
import { count, day, words } from "@/lib/format";
import type { Debt } from "@/lib/types";
import { useApi } from "@/lib/use-api";

export function DebtScreen() {
  const debt = useApi<Debt>("/debt");
  return (
    <div className="h-full overflow-y-auto p-6">
      <header className="mb-6">
        <h1 className="text-xl font-semibold">Trust Debt</h1>
        <p className="text-muted">Which unsolved problems are piling up, what do they cost if we wait, and which should be solved first?</p>
      </header>
      <div className="max-w-5xl"><Wait on={debt}>{(d) => <Content d={d} />}</Wait></div>
    </div>
  );
}

function Content({ d }: { d: Debt }) {
  const later = d.if_ignored.at(-1);
  const points = (list: { date: string; points: number }[]) => list.map((p) => ({ date: p.date, score: p.points }));
  const highest = Math.max(...[...d.history, ...d.if_ignored].map((p) => p.points), 1);
  return (
    <>
      <Section title="Today">
        <div className="mb-5 flex flex-wrap gap-10">
          <Figure value={d.total} label="points, not money" />
          {later && <Figure value={later.points} label={`on ${day(later.date)}, if nothing is fixed and nothing new appears`} />}
        </div>
        {d.history.length > 0 && <HistoryChart points={points(d.history)} projected={points(d.if_ignored)} name="trust debt" top={Math.ceil(highest / 200) * 200} />}
        <p className="text-muted mt-3 max-w-2xl text-xs">
          Every unsolved problem has points. They grow by 5% a month for at most two years, and every further kind of problem on the same
          identity adds a quarter. These weights are a choice of this project, not a measurement. The dashed line only continues the sum.
        </p>
      </Section>
      <Section title="Solve these first">
        <Problems rows={d.fix_first} />
      </Section>
      {d.combinations.length > 0 && (
        <Section title="Harmless one by one, serious together" status="simulated">
          <ul className="space-y-4">
            {d.combinations.map((c) => (
              <li key={c.identity}>
                <p><Who id={c.identity} /> can reach things worth {c.together} with all of these, but only {c.worst_alone} with the worst one alone:</p>
                <ul className="text-muted mt-1 list-disc pl-5">{c.problems.map((p) => <li key={p}>{p}</li>)}</ul>
              </li>
            ))}
          </ul>
        </Section>
      )}
      <Section title="What it consists of">
        <div className="grid gap-8 md:grid-cols-2">
          <Sums title="By kind of problem" rows={Object.entries(d.by_kind).map(([k, v]) => ({ key: k, label: words(k), points: v! }))} />
          <Sums title="By identity" rows={d.identities.map((i) => ({ key: i.identity, label: <Who id={i.identity} />, points: i.points }))} />
        </div>
        <p className="text-muted mt-3 text-xs">The extra for several kinds of problems on one identity is part of the second table only.{d.identities.length === 20 && " It lists the 20 identities with most points."}</p>
      </Section>
      <Section title="Already solved">
        {d.solved.length ? (
          <ul className="space-y-3">
            {d.solved.map((s, i) => (
              <li key={i}>
                <p className="text-muted text-xs">{day(s.from)} to {day(s.until)}</p>
                <p><Who id={s.identity} />: {s.detail}</p>
                <Evidence ids={s.evidence} />
              </li>
            ))}
          </ul>
        ) : <p>No problem on record has been solved yet.</p>}
      </Section>
    </>
  );
}

const Who = ({ id }: { id: string }) => <Link className="underline underline-offset-3" href={`/drift?identity=${encodeURIComponent(id)}`}><Id>{id}</Id></Link>;

function Problems({ rows }: { rows: Debt["fix_first"] }) {
  if (!rows.length) return <p>There is no open problem.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead className="table-head"><tr><th className="text-right">Saves</th><th>Identity</th><th>Problem</th><th>Open since</th><th>Evidence</th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-line border-b align-baseline">
              <td className="py-2 pr-4 text-right tabular-nums">{r.saves}</td>
              <td className="pr-4"><Who id={r.identity} /></td>
              <td className="pr-4">{r.detail}</td>
              <td className="pr-4 whitespace-nowrap">{day(r.open_since)}</td>
              <td><Evidence ids={r.evidence} show={2} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-muted mt-3 text-xs">The {count(rows.length, "problem")} whose solution saves most today, including the extra for combinations.</p>
    </div>
  );
}

function Sums({ title, rows }: { title: string; rows: { key: string; label: React.ReactNode; points: number }[] }) {
  return (
    <table className="self-start">
      <thead className="table-head"><tr><th>{title}</th><th className="text-right">Points</th></tr></thead>
      <tbody>{rows.map((r) => <tr key={r.key} className="border-line border-b"><td className="py-1.5 pr-6">{r.label}</td><td className="text-right tabular-nums">{r.points}</td></tr>)}</tbody>
    </table>
  );
}
