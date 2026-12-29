import type { ReactNode } from "react";
import type { Loaded } from "@/lib/use-api";
import type { Status } from "@/lib/types";

/** An id such as agent:ledger-sweeper, with the part that names it standing out. */
export function Id({ children }: { children: string }) {
  const cut = children.indexOf(":") + 1;
  return (
    <span className="font-mono text-[0.93em] break-words">
      <span className="text-muted">{children.slice(0, cut)}</span>{children.slice(cut)}
    </span>
  );
}

const MEANING: Record<Status, string> = {
  declared: "The registry says so",
  observed: "The logs show it directly",
  inferred: "Deduced from patterns, not proven",
  simulated: "Calculated on a copy, never happened",
  planned: "Hypothetical: a project wants it, it does not exist yet",
};
export const COLOR: Record<Status, string> = {
  declared: "var(--color-declared)", observed: "var(--color-observed)",
  inferred: "var(--color-inferred)", simulated: "var(--color-simulated)", planned: "var(--color-simulated)",
};
export const DASH: Record<Status, string | undefined> = {
  declared: undefined, observed: undefined, inferred: "6 4", simulated: "2 3", planned: "1 5",
};

/** Says how we know something: with a word, a colour and a line style, so it never depends on colour alone. */
export function Provenance({ status }: { status: Status }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs" title={MEANING[status]}>
      <svg width="18" height="6" aria-hidden="true">
        <line x1="0" y1="3" x2="18" y2="3" stroke={COLOR[status]} strokeWidth="2.5" strokeDasharray={DASH[status]} />
      </svg>
      {status}
    </span>
  );
}

/** A titled part of a screen that states where its content comes from. */
export function Section({ title, status, aside, children }: { title: string; status?: Status; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="border-line border-t py-5 first:border-t-0 first:pt-0">
      <header className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <h2 className="heading">{title}</h2>
        {status && <Provenance status={status} />}
        {aside && <div className="ml-auto">{aside}</div>}
      </header>
      {children}
    </section>
  );
}

/** One number that matters, with the sentence that explains it. */
export function Figure({ value, label, alarming }: { value: ReactNode; label: string; alarming?: boolean }) {
  return (
    <div>
      <div className={`text-2xl font-semibold tabular-nums ${alarming ? "text-danger" : ""}`}>{value}</div>
      <div className="text-muted text-xs">{label}</div>
    </div>
  );
}

export function Problem({ children }: { children: ReactNode }) {
  return <p role="alert" className="text-danger py-2">{children}</p>;
}

/** Shows the loading and error states once, so that every screen handles both. */
export function Wait<T>({ on, children }: { on: Loaded<T>; children: (data: T) => ReactNode }) {
  if (on.data !== undefined) return <>{children(on.data)}</>;
  if (on.error)
    return <Problem>{on.error} <button className="underline" onClick={on.reload}>Try again</button></Problem>;
  return <p className="text-muted py-2" role="status">Loading…</p>;
}

export function Assumptions({ items }: { items: string[] }) {
  return (
    <details className="text-muted mt-4 text-xs">
      <summary className="cursor-pointer">What this assumes</summary>
      <ul className="mt-2 list-disc space-y-1 pl-5">{items.map((a) => <li key={a}>{a}</li>)}</ul>
    </details>
  );
}
