"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Id, Problem } from "./basics";
import { moment, words } from "@/lib/format";
import { useApi } from "@/lib/use-api";

const Open = createContext<(id: string) => void>(() => {});

/** Lets any screen open a source record beside its content. */
export function EvidenceProvider({ children }: { children: ReactNode }) {
  const [id, setId] = useState<string>();
  const close = useCallback(() => setId(undefined), []);
  return (
    <Open value={setId}>
      {children}
      {id && <Drawer key={id} id={id} onClose={close} />}
    </Open>
  );
}

/** Links to the records behind a claim. Long lists start short. */
export function Evidence({ ids, show = 3 }: { ids: readonly string[]; show?: number }) {
  const open = useContext(Open);
  const [all, setAll] = useState(false);
  if (!ids.length) return <span className="text-muted text-xs">no single record</span>;
  const visible = all ? ids : ids.slice(0, show);
  return (
    <span className="inline-flex flex-wrap items-baseline gap-x-2 gap-y-1">
      {visible.map((id) => (
        <button key={id} type="button" onClick={() => open(id)} aria-label={`Open evidence ${id}`}
          className="decoration-muted hover:text-text text-muted font-mono text-xs underline underline-offset-3">{id}</button>
      ))}
      {ids.length > visible.length && (
        <button type="button" className="text-muted hover:text-text text-xs" onClick={() => setAll(true)}>
          and {ids.length - visible.length} more
        </button>
      )}
    </span>
  );
}

function Value({ value }: { value: unknown }) {
  if (value === null || value === "" || (Array.isArray(value) && !value.length)) return <span className="text-muted">none</span>;
  if (Array.isArray(value)) return <ul>{value.map((v) => <li key={String(v)}><Id>{String(v)}</Id></li>)}</ul>;
  if (typeof value === "string") return /^\d{4}-\d\d-\d\dT/.test(value) ? moment(value) : <Id>{value}</Id>;
  return typeof value === "boolean" ? (value ? "yes" : "no") : String(value);
}

function Drawer({ id, onClose }: { id: string; onClose: () => void }) {
  const record = useApi<Record<string, unknown>>(`/evidence/${encodeURIComponent(id)}`);
  const closeButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    closeButton.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      before?.focus();
    };
  }, [onClose]);
  return (
    <aside role="dialog" aria-label={`Evidence ${id}`}
      className="bg-raised border-line fixed inset-y-0 right-0 z-20 w-full max-w-sm overflow-y-auto border-l p-5 shadow-2xl">
      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <p className="text-muted text-xs">Source record{record.data ? `: ${words(String(record.data.kind))}` : ""}</p>
          <h2 className="heading"><Id>{id}</Id></h2>
        </div>
        <button ref={closeButton} type="button" className="button-quiet" onClick={onClose}>Close</button>
      </div>
      {record.error && <Problem>{record.error}</Problem>}
      {record.loading && <p className="text-muted" role="status">Loading…</p>}
      {record.data && (
        <dl className="grid grid-cols-[7rem_1fr] gap-x-4 gap-y-2.5">
          {Object.entries(record.data).filter(([k]) => k !== "kind" && k !== "id").map(([k, v]) => (
            <div key={k} className="contents"><dt className="text-muted">{words(k)}</dt><dd><Value value={v} /></dd></div>
          ))}
        </dl>
      )}
    </aside>
  );
}
