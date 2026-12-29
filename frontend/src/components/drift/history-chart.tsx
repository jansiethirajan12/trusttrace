"use client";

import { useState, type PointerEvent } from "react";
import { day } from "@/lib/format";

const W = 760, H = 220, LEFT = 32, RIGHT = 12, TOP = 12, BOTTOM = 24;

/** The weekly drift score as one line, with the alert line for comparison. The table below holds the same numbers. */
export function HistoryChart({ points, alertLine }: { points: { date: string; score: number }[]; alertLine: number }) {
  const [at, setAt] = useState<number>();
  const x = (i: number) => LEFT + (i / Math.max(1, points.length - 1)) * (W - LEFT - RIGHT);
  const y = (score: number) => TOP + (1 - score / 100) * (H - TOP - BOTTOM);
  const months = points.flatMap((p, i) => (i === 0 || p.date.slice(0, 7) !== points[i - 1]!.date.slice(0, 7) ? [i] : []));
  const shown = at === undefined ? undefined : points[at];

  function follow(e: PointerEvent<SVGSVGElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const inside = ((e.clientX - box.left) / box.width) * W;
    const i = Math.round(((inside - LEFT) / (W - LEFT - RIGHT)) * (points.length - 1));
    setAt(Math.min(points.length - 1, Math.max(0, i)));
  }

  return (
    <figure>
      <div className="relative max-w-3xl">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" onPointerMove={follow} onPointerLeave={() => setAt(undefined)}
          aria-label={`Weekly drift score from ${day(points[0]!.date)} to ${day(points.at(-1)!.date)}, ending at ${points.at(-1)!.score} of 100`}>
          {[0, 50, 100].map((s) => (
            <g key={s}>
              <line x1={LEFT} x2={W - RIGHT} y1={y(s)} y2={y(s)} stroke="var(--color-line)" />
              <text x={LEFT - 8} y={y(s) + 4} textAnchor="end" fontSize="11" fill="var(--color-muted)">{s}</text>
            </g>
          ))}
          {months.slice(1).map((i) => (
            <text key={i} x={x(i)} y={H - 6} textAnchor="middle" fontSize="11" fill="var(--color-muted)">
              {new Date(points[i]!.date).toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" })}
            </text>
          ))}
          <line x1={LEFT} x2={W - RIGHT} y1={y(alertLine)} y2={y(alertLine)} stroke="var(--color-danger)" strokeDasharray="4 4" />
          <text x={LEFT + 6} y={y(alertLine) - 6} fontSize="11" fill="var(--color-muted)">alert line, {alertLine}</text>
          <polyline fill="none" stroke="var(--color-text)" strokeWidth="2" strokeLinejoin="round" points={points.map((p, i) => `${x(i)},${y(p.score)}`).join(" ")} />
          {at !== undefined && <line x1={x(at)} x2={x(at)} y1={TOP} y2={H - BOTTOM} stroke="var(--color-muted)" />}
          {(at !== undefined ? [at] : [points.length - 1]).map((i) => (
            <circle key={i} cx={x(i)} cy={y(points[i]!.score)} r="4.5" fill="var(--color-text)" stroke="var(--color-page)" strokeWidth="2" />
          ))}
        </svg>
        {shown && (
          <div className="bg-raised border-line pointer-events-none absolute top-0 rounded border px-2 py-1 text-xs whitespace-nowrap"
            style={{ left: `${(x(at!) / W) * 100}%`, transform: `translateX(${at! > points.length / 2 ? "calc(-100% - 8px)" : "8px"})` }}>
            <strong className="tabular-nums">{shown.score}</strong> <span className="text-muted">on {day(shown.date)}</span>
          </div>
        )}
      </div>
      <details className="mt-2 text-xs">
        <summary className="text-muted cursor-pointer">Show as a table</summary>
        <table className="mt-2"><thead className="table-head"><tr><th>Week</th><th>Score</th></tr></thead>
          <tbody>{points.map((p) => <tr key={p.date}><td className="pr-6">{day(p.date)}</td><td className="text-right tabular-nums">{p.score}</td></tr>)}</tbody></table>
      </details>
    </figure>
  );
}
