import { Fragment } from "react";
import type { RiskAssessment, RiskMethod, RiskRating } from "@/lib/types";

/** Darker to lighter: one scale without traffic lights. The word is always there, so nothing depends on the shade. */
const shade = (rank: number, of: number) => `color-mix(in srgb, var(--color-text) ${Math.round(4 + (rank / Math.max(1, of - 1)) * 26)}%, var(--color-page))`;

/** The bank's own matrix, with the place of the risk before and after its controls. */
export function Matrix({ m, a }: { m: RiskMethod; a?: RiskAssessment }) {
  const b = m.body;
  const before = a && [a.likelihood, Math.max(...Object.values(a.impacts))], after = a && [a.likelihood_after, a.impact_after];
  const at = (place: number[] | undefined, l: number, i: number) => place?.[0] === l && place[1] === i;
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Risk matrix">
      <table className="border-separate border-spacing-0.5 text-xs">
        <caption className="text-muted pb-2 text-left">Likelihood from bottom to top, impact from left to right, by version {m.version} of the method</caption>
        <tbody>
          {b.likelihood.map((level, n) => n + 1).reverse().map((l) => (
            <tr key={l}>
              <th scope="row" className="text-muted pr-2 text-right font-normal" title={b.likelihood[l - 1]!.meaning}>{b.likelihood[l - 1]!.name}</th>
              {b.impact.map((level, n) => {
                const rating = b.matrix[l - 1]![n]!, from = at(before, l, n + 1), to = at(after, l, n + 1);
                return (
                  <td key={level.name} className={`h-12 w-24 rounded px-2 align-top ${from || to ? "outline-text outline-2" : ""} ${from && !to ? "outline-dashed" : ""}`}
                    style={{ background: shade(b.ratings.indexOf(rating), b.ratings.length) }}>
                    <span className="block pt-1">{rating}</span>
                    {(from || to) && <span className="block font-medium">{from && to ? "before and after" : from ? "before" : "after"}</span>}
                  </td>
                );
              })}
            </tr>
          ))}
          <tr><td />{b.impact.map((x) => <th key={x.name} scope="col" className="text-muted pt-1 font-normal" title={x.meaning}>{x.name}</th>)}</tr>
        </tbody>
      </table>
    </div>
  );
}

export function Ratings({ r, limit }: { r: RiskRating; limit?: string }) {
  const values = [["Without controls", r.inherent], ["With what is shown to work", r.residual], ...(limit ? [["Limit of the bank", limit]] : [])];
  return (
    <dl className="flex flex-wrap gap-x-10 gap-y-3">{values.map(([label, value]) => (
      <div key={label}><dt className="text-muted text-xs">{label}</dt><dd className="text-2xl font-semibold">{value}</dd></div>
    ))}</dl>
  );
}

export function Why({ lines }: { lines: string[] }) {
  return <ol className="list-decimal space-y-1 pl-5">{lines.map((line, i) => <li key={i}>{line}</li>)}</ol>;
}

/** What people judged, kept apart from what was calculated. */
export function Judged({ a }: { a: RiskAssessment }) {
  return (
    <dl className="grid max-w-3xl gap-x-6 gap-y-2 sm:grid-cols-[10rem_1fr]">
      <dt className="text-muted">What could happen</dt><dd>{a.scenario}</dd>
      <dt className="text-muted">Likelihood</dt><dd>{a.likelihood}, {a.likelihood_name}. <span className="text-muted">{a.likelihood_reason}</span></dd>
      <dt className="text-muted">Impact</dt><dd>{Object.entries(a.impacts).map(([area, n]) => `${area} ${n} (${a.impact_names[area]})`).join(", ")}. <span className="text-muted">{a.impact_reason}</span></dd>
      {a.controls.map((c) => (
        <Fragment key={c.control}><dt className="text-muted">{c.name}</dt><dd>{c.meaning}. <span className="text-muted">{c.reason}</span></dd></Fragment>
      ))}
    </dl>
  );
}
