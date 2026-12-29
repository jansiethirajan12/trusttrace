"use client";

import { useState, type PointerEvent } from "react";
import { day } from "@/lib/format";

const W = 760, H = 220, LEFT = 32, RIGHT = 12, TOP = 12, BOTTOM = 24;

/** The first day of every month in between, so that the labels stand where the months really begin. */
function monthsBetween(from: number, to: number): number[] {
  const first = new Date(from), out: number[] = [];
  for (let m = 1; ; m++) {
    const t = Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + m, 1);
    if (t > to) return out;
    out.push(t);
  }
}

interface Point { date: string; score: number }

/** One measure over time. `projected` continues it as a dashed line. The table below holds the same numbers. */
export function HistoryChart({ points: past, projected = [], alertLine, name = "drift score", top = 100 }:
  { points: Point[]; projected?: Point[]; alertLine?: number; name?: string; top?: number }) {
  const [at, setAt] = useState<number>();
  const points = [...past, ...projected];
  const time = (p: Point) => new Date(p.date).getTime();
  const begin = time(points[0]!), span = Math.max(1, time(points.at(-1)!) - begin);
  const x = (i: number) => LEFT + ((time(points[i]!) - begin) / span) * (W - LEFT - RIGHT);
  const y = (score: number) => TOP + (1 - score / top) * (H - TOP - BOTTOM);
  const line = (from: number, to: number) => points.slice(from, to).map((p, i) => `${x(from + i)},${y(p.score)}`).join(" ");
  const today = past.length - 1;
  const months = monthsBetween(begin, begin + span);
  const shown = at === undefined ? undefined : points[at];

  function follow(e: PointerEvent<SVGSVGElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const inside = ((e.clientX - box.left) / box.width) * W;
    setAt(points.reduce((best, _, i) => (Math.abs(x(i) - inside) < Math.abs(x(best) - inside) ? i : best), 0));
  }

  return (
    <figure>
      <div className="relative max-w-3xl">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" onPointerMove={follow} onPointerLeave={() => setAt(undefined)}
          aria-label={`Weekly ${name} from ${day(past[0]!.date)} to ${day(past[today]!.date)}, ending at ${past[today]!.score}${top === 100 ? " of 100" : ""}`}>
          {[0, top / 2, top].map((s) => (
            <g key={s}>
              <line x1={LEFT} x2={W - RIGHT} y1={y(s)} y2={y(s)} stroke="var(--color-line)" />
              <text x={LEFT - 8} y={y(s) + 4} textAnchor="end" fontSize="11" fill="var(--color-muted)">{s}</text>
            </g>
          ))}
          {months.map((t) => (
            <text key={t} x={LEFT + ((t - begin) / span) * (W - LEFT - RIGHT)} y={H - 6} textAnchor="middle" fontSize="11" fill="var(--color-muted)">
              {new Date(t).toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" })}
            </text>
          ))}
          {alertLine !== undefined && (
            <>
              <line x1={LEFT} x2={W - RIGHT} y1={y(alertLine)} y2={y(alertLine)} stroke="var(--color-danger)" strokeDasharray="4 4" />
              <text x={LEFT + 6} y={y(alertLine) - 6} fontSize="11" fill="var(--color-muted)">alert line, {alertLine}</text>
            </>
          )}
          <polyline fill="none" stroke="var(--color-text)" strokeWidth="2" strokeLinejoin="round" points={line(0, past.length)} />
          {projected.length > 0 && (
            <>
              <polyline fill="none" stroke="var(--color-muted)" strokeWidth="2" strokeDasharray="2 5" points={line(today, points.length)} />
              <text x={W - RIGHT} y={y(points.at(-1)!.score) + 24} textAnchor="end" fontSize="11" fill="var(--color-muted)">if nothing is fixed</text>
            </>
          )}
          {at !== undefined && <line x1={x(at)} x2={x(at)} y1={TOP} y2={H - BOTTOM} stroke="var(--color-muted)" />}
          {(at !== undefined ? [at] : [today]).map((i) => (
            <circle key={i} cx={x(i)} cy={y(points[i]!.score)} r="4.5" fill="var(--color-text)" stroke="var(--color-page)" strokeWidth="2" />
          ))}
        </svg>
        {shown && (
          <div className="bg-raised border-line pointer-events-none absolute top-0 rounded border px-2 py-1 text-xs whitespace-nowrap"
            style={{ left: `${(x(at!) / W) * 100}%`, transform: `translateX(${x(at!) > W / 2 ? "calc(-100% - 8px)" : "8px"})` }}>
            <strong className="tabular-nums">{shown.score}</strong> <span className="text-muted">on {day(shown.date)}{at! > today ? ", projected" : ""}</span>
          </div>
        )}
      </div>
      <details className="mt-2 text-xs">
        <summary className="text-muted cursor-pointer">Show as a table</summary>
        <table className="mt-2"><thead className="table-head"><tr><th>Date</th><th className="text-right">{name === "drift score" ? "Score" : "Points"}</th></tr></thead>
          <tbody>{points.map((p, i) => <tr key={p.date}><td className="pr-6">{day(p.date)}{i > today ? ", projected" : ""}</td><td className="text-right tabular-nums">{p.score}</td></tr>)}</tbody></table>
      </details>
    </figure>
  );
}
