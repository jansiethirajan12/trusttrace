import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { Experiments } from "@/components/experiments";
import * as sample from "@/samples";
import { sentBodies, show, type Answers } from "./fake-api";

const PATH = "/api/research/experiments";
const nothing = { ...sample.experiments, done: [] };
const open = (answers: Answers = {}, role?: string) =>
  show(<Experiments />, { [`GET ${PATH}`]: sample.experiments, [`GET ${PATH}/1`]: sample.experiment, ...answers }, role);

test("the chosen settings are sent as numbers", async () => {
  const running = { settings: sample.experiment.settings, by: "sam", done: 0, of: 2 };
  const asked = open({ [`GET ${PATH}`]: nothing, [`POST ${PATH}`]: running });
  const many = await screen.findByLabelText(/How many companies/);
  await userEvent.clear(many);
  await userEvent.type(many, "2");
  const lost = screen.getByLabelText(/Missing approvals/);
  await userEvent.clear(lost);
  await userEvent.type(lost, "20");
  await userEvent.click(screen.getByRole("button", { name: "Run it" }));
  expect(sentBodies(asked, PATH)).toEqual([{ problems: "random", first: 1, companies: 2, lost_events: 0, lost_traces: 0, lost_approvals: 20 }]);
});

test("while one is running its progress is shown and no second one can be started", async () => {
  open({ [`GET ${PATH}`]: { ...nothing, running: { settings: sample.experiment.settings, by: "mara", done: 1, of: 3 } } });
  expect(await screen.findByText(/^Measuring: 1 of 3 done/)).toHaveAttribute("role", "status");
  expect(screen.getByRole("button", { name: "Measuring…" })).toBeDisabled();
});

test("a failed experiment is said out loud and leaves no result", async () => {
  open({ [`GET ${PATH}`]: { ...nothing, problem: "The last experiment did not finish, so it has no result." } });
  expect(await screen.findByRole("alert")).toHaveTextContent("did not finish");
  expect(screen.queryByText("Finished experiments")).toBeNull();
});

test("a finished one shows the measured numbers and how it compares", async () => {
  open();
  await userEvent.click(await screen.findByRole("button", { name: /^1\. Random problems/ }));
  expect(await screen.findByText(/Every value equals the published one/)).toBeInTheDocument();
  const change = sample.experiment.result.change.graph.links_recall.mean;
  const table = screen.getByRole("table", { name: /What the missing records changed/ });
  const cells = within(within(table).getByRole("row", { name: /^Hidden links found/ })).getAllByRole("cell");
  expect(cells[1]!.textContent).toContain(Math.abs(100 * change).toFixed(1));
  const found = within(screen.getByRole("table", { name: "Hidden relationships" })).getByRole("row", { name: /^Hidden links found/ });
  expect(found.textContent).not.toContain(" to "); // one company has no interval
  expect(screen.getByRole("button", { name: "Download the report" })).toBeEnabled();
});

test("a viewer can read but not start", async () => {
  open({}, "viewer");
  expect(await screen.findByRole("button", { name: "Run it" })).toBeDisabled();
  expect(screen.getByRole("button", { name: /^1\. Random problems/ })).toBeEnabled();
});
