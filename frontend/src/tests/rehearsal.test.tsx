import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { RehearsalScreen, steps } from "@/components/rehearsal/rehearsal";
import * as sample from "@/samples";
import { sentBodies, show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const AGENT = "agent:ledger-sweeper";
const answers = {
  "GET /api/identities": sample.identities, "POST /api/simulations/rehearse": sample.rehearsal,
  "POST /api/simulations/containment": sample.containment,
  "POST /api/simulations/fixes": { ...sample.containment.options[1]!, action: "two fixes together" },
  "POST /api/findings": { seq: 4, hash: "abc" },
};
beforeEach(() => address.set(`/?identity=${AGENT}`));

test("rehearse, contain, combine two fixes and record the finding", async () => {
  const user = userEvent.setup();
  const asked = show(<RehearsalScreen />, answers);
  const start = await screen.findByRole("button", { name: "Rehearse a breach" });
  await vi.waitFor(() => expect(start).toBeEnabled());
  await user.click(start);
  expect(await screen.findByText(sample.rehearsal.warning)).toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Find the smallest safe fix" }));
  expect((await screen.findAllByText(sample.containment.recommendation.action)).length).toBeGreaterThan(0);

  const boxes = within(screen.getAllByRole("table").at(-1)!).getAllByRole("checkbox");
  await user.click(boxes[0]!);
  await user.click(boxes[1]!);
  await user.click(screen.getByRole("button", { name: "Try 2 together on a copy" }));
  expect(await screen.findByText("two fixes together")).toBeInTheDocument();
  const sent = sentBodies(asked, "/api/simulations/fixes") as { fixes: unknown[] }[];
  const offered = sample.containment.options.filter((o) => o.reduction > 0 && o.breaks_nothing_known);
  expect(sent[0]!.fixes).toEqual([...offered[0]!.fixes, ...offered[1]!.fixes]);

  await user.click(screen.getByRole("button", { name: "Record this finding" }));
  expect(await screen.findByRole("link", { name: /Evidence Room/ })).toHaveAttribute("href", "/evidence?entry=4");
  expect(sentBodies(asked, "/api/findings")).toEqual([{ identity: AGENT }]); // only the name, never the result
});

test("fixes that would break work are hidden until asked for", async () => {
  show(<RehearsalScreen />, answers);
  const start = await screen.findByRole("button", { name: "Rehearse a breach" });
  await vi.waitFor(() => expect(start).toBeEnabled());
  await userEvent.click(start);
  await userEvent.click(await screen.findByRole("button", { name: "Find the smallest safe fix" }));
  const rows = () => within(screen.getAllByRole("table").at(-1)!).getAllByRole("checkbox").length;
  await screen.findByText("Compare and combine fixes");
  const safe = rows();
  await userEvent.click(screen.getByLabelText("Only fixes that help and break nothing"));
  expect(rows()).toBe(sample.containment.options.length);
  expect(rows()).toBeGreaterThan(safe);
});

test("a viewer sees why nothing can be started", async () => {
  show(<RehearsalScreen />, answers, "viewer");
  expect(await screen.findByText(/can read results but not start/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Rehearse a breach" })).toBeDisabled();
});

test("every step of a route has one rule leading to it", () => {
  for (const p of sample.rehearsal.paths) expect(steps(p).joins).toHaveLength(steps(p).links.length - 1);
});
