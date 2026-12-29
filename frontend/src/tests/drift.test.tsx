import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { DriftScreen } from "@/components/drift/drift";
import { HistoryChart } from "@/components/drift/history-chart";
import { render } from "@testing-library/react";
import * as sample from "@/samples";
import { show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const PATH = "GET /api/identities/agent:ledger-sweeper";
beforeEach(() => address.set("/?identity=agent:ledger-sweeper"));

test("the score, its causes and what the identity really did are shown together", async () => {
  show(<DriftScreen />, { "GET /api/identities": sample.identities, [`${PATH}/drift`]: sample.drift, [`${PATH}/behaviour`]: sample.behaviour });
  expect(await screen.findByText(/with one large jump/)).toBeInTheDocument();
  for (const dimension of Object.keys(sample.drift.by_dimension)) expect(screen.getAllByText(dimension)[0]).toBeInTheDocument();
  expect(await screen.findAllByText("not approved")).toHaveLength(sample.behaviour.filter((u) => u.verdict === "not approved").length);
});

test("a quiet identity without history is not drawn as an empty chart", async () => {
  const quiet = { ...sample.drift, score: 0, pattern: "quiet", by_dimension: {}, first_alert: null, history: [], timeline: [] };
  show(<DriftScreen />, { "GET /api/identities": [], [`${PATH}/drift`]: quiet, [`${PATH}/behaviour`]: [] });
  expect(await screen.findByText(/never crossed/)).toBeInTheDocument();
  expect(screen.queryByRole("img")).toBeNull();
});

test("each month is labelled where it begins, whatever days the points are from", () => {
  const points = ["2026-12-01", "2026-12-31", "2027-01-30", "2027-03-01"].map((date) => ({ date, score: 1 }));
  const { container } = render(<HistoryChart points={points} />);
  const at = [...container.querySelectorAll("svg text")].filter((t) => /Jan|Feb|Mar/.test(t.textContent!)).map((t) => Number(t.getAttribute("x")));
  expect(at).toHaveLength(3);
  expect(at[1]! - at[0]!).toBeCloseTo((31 / 90) * 716, 0); // January is 31 of these 90 days
});

test("a solved problem says when it was solved", async () => {
  const path = "GET /api/identities/agent:ledger-sweeper";
  show(<DriftScreen />, { "GET /api/identities": [], [`${path}/drift`]: sample.solved, [`${path}/behaviour`]: [] });
  expect(await screen.findByText(/13 Aug 2026, solved on 17 Sept? 2026/)).toBeInTheDocument();
  expect(screen.getByText(/Today it is below the line again/)).toBeInTheDocument();
});

test("the chart keeps a table with every point", () => {
  render(<HistoryChart points={sample.drift.history} alertLine={30} />);
  fireEvent.click(screen.getByText("Show as a table"));
  expect(screen.getAllByRole("row")).toHaveLength(sample.drift.history.length + 1);
});
