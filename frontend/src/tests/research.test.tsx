import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { ResearchLab } from "@/components/research";
import type { ResearchResults } from "@/lib/types";
import * as sample from "@/samples";
import { show } from "./fake-api";

const open = (answer: unknown) => show(<ResearchLab />, { "GET /api/research": answer, "GET /api/research/experiments": sample.experiments });
const row = (name: string) => within(screen.getByRole("row", { name: new RegExp(`^${name}`) })).getAllByRole("cell").map((c) => c.textContent);

test("without results it says pending and shows no numbers", async () => {
  open({ state: "pending" });
  expect(await screen.findByText(/Pending: no experiment has been run/)).toBeInTheDocument();
  expect(screen.queryByRole("table")).toBeNull();
});

test("every claim is shown with its verdict, whatever that is", async () => {
  open({ ...sample.research, hypotheses: sample.research.hypotheses.map((h, i) => ({ ...h, verdict: i ? "supported" : "not supported" })) });
  expect(await screen.findByText("not supported")).toBeInTheDocument();
  expect(screen.getAllByText("supported")).toHaveLength(3);
  for (const h of sample.research.hypotheses) expect(screen.getByText(h.claim)).toBeInTheDocument();
});

test("the numbers are the measured ones, and change with the data", async () => {
  open(sample.research);
  await screen.findByText("Four claims, tested");
  const expected = (data: "random" | "damaged") => (["static", "graph", "temporal"] as const).map((a) => {
    const v = sample.research.summary[data].approaches[a].links_recall;
    return `${(100 * v.mean).toFixed(1)}%${(100 * v.low).toFixed(1)} to ${(100 * v.high).toFixed(1)}`;
  });
  expect(row("Hidden links found")).toEqual(expected("random"));
  await userEvent.selectOptions(screen.getByLabelText("Data"), "damaged");
  expect(row("Hidden links found")).toEqual(expected("damaged"));
});

test("a measure without anything to measure is not shown as zero", async () => {
  const changed = structuredClone(sample.research) as unknown as ResearchResults;
  changed.summary.random.approaches.static.links_precision = { mean: null, low: null, high: null, n: 0 };
  open(changed);
  await screen.findByText("Four claims, tested");
  expect(row("Reported links that are real")[0]).toBe("nothing to measure");
});

test("old results carry a warning", async () => {
  open({ ...sample.research, state: "outdated" });
  expect(await screen.findByRole("alert")).toHaveTextContent("older version");
});
