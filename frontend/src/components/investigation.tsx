"use client";

import { useState, type ReactNode } from "react";
import { Id, Wait } from "./basics";
import { useIdentity } from "./use-identity";
import { words } from "@/lib/format";
import type { IdentityRow } from "@/lib/types";
import { useApi } from "@/lib/use-api";

/** The frame shared by all screens that look at one identity: choose it on the left, study it on the right. */
export function Investigation({ title, question, children }: { title: string; question: string; children: (id: string) => ReactNode }) {
  const [identity, choose] = useIdentity();
  const list = useApi<IdentityRow[]>("/identities");
  return (
    <div className="flex h-full flex-col lg:flex-row">
      <aside aria-label="Identities" className="border-line flex max-h-64 shrink-0 flex-col border-b lg:max-h-none lg:w-64 lg:border-r lg:border-b-0">
        <Wait on={list}>{(rows) => <Choices rows={rows} chosen={identity} onChoose={choose} />}</Wait>
      </aside>
      <div className="min-w-0 flex-1 overflow-y-auto p-6">
        <header className="mb-6">
          <h1 className="text-xl font-semibold">{title}</h1>
          <p className="text-muted">{question}</p>
        </header>
        {/* key: choosing someone else starts afresh, so results of two identities can never mix */}
        {identity ? <div key={identity} className="max-w-5xl">{children(identity)}</div>
          : <p>Choose an identity from the list. Those furthest from what was approved come first.</p>}
      </div>
    </div>
  );
}

function Choices({ rows, chosen, onChoose }: { rows: IdentityRow[]; chosen: string | null; onChoose: (id: string) => void }) {
  const [search, setSearch] = useState("");
  const wanted = search.trim().toLowerCase();
  const shown = rows.filter((r) => r.id.toLowerCase().includes(wanted) || words(r.type).includes(wanted));
  return (
    <>
      <div className="p-3">
        <input type="search" className="field" aria-label="Find an identity" placeholder="Find an identity" value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      <ul className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {shown.map((r) => (
          <li key={r.id}>
            <button type="button" aria-current={r.id === chosen || undefined} onClick={() => onChoose(r.id)}
              className="hover:bg-raised aria-[current]:bg-raised flex w-full items-baseline justify-between gap-2 rounded px-2 py-1.5 text-left">
              <span className="min-w-0"><Id>{r.id}</Id></span>
              {r.drift > 0 && <span className="text-muted text-xs tabular-nums" title="Trust drift today, 0 to 100">{r.drift}</span>}
            </button>
          </li>
        ))}
        {!shown.length && <li className="text-muted px-2">No identity matches.</li>}
      </ul>
    </>
  );
}
