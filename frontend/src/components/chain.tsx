import { Fragment, type ReactNode } from "react";
import { Id } from "./basics";

export interface Link { id: string; note?: ReactNode; alarming?: boolean }

/** A route from left to right: how authority travelled, or how an attack could. `joins` describes each arrow. */
export function Chain({ links, joins = [], color = "var(--color-muted)", dash }: { links: Link[]; joins?: string[]; color?: string; dash?: string }) {
  return (
    <ol className="flex flex-wrap items-stretch gap-y-3">
      {links.map((l, i) => (
        <Fragment key={`${l.id}-${i}`}>
          {i > 0 && (
            <li aria-hidden={!joins[i - 1]} className={`flex flex-col items-center justify-center px-1 text-center ${joins[i - 1] ? "w-28" : "w-12"}`}>
              <span className="text-muted text-xs">{joins[i - 1]}</span>
              <svg width="100%" height="10" aria-hidden="true">
                <line x1="0" y1="5" x2="100%" y2="5" stroke={color} strokeWidth="2" strokeDasharray={dash} />
                <svg x="100%" overflow="visible"><path d="M-8 0 L0 5 L-8 10 Z" fill={color} /></svg>
              </svg>
            </li>
          )}
          <li className={`bg-panel max-w-60 rounded border px-3 py-2 ${l.alarming ? "border-danger" : "border-line"}`}>
            <Id>{l.id}</Id>
            {l.note && <div className={`mt-0.5 text-xs ${l.alarming ? "text-danger" : "text-muted"}`}>{l.note}</div>}
          </li>
        </Fragment>
      ))}
    </ol>
  );
}
