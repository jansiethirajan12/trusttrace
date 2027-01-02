import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { ControlScreen } from "@/components/controls/controls";
import * as sample from "@/samples";
import type { ControlSummary, ControlView } from "@/lib/types";
import { sentBodies, show, type Answers } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const BASE = "/api/governance/halden-bank/controls";
const JONAS = "human:jonas-feld", AMARA = "human:amara-diallo", SOFIA = "human:sofia-lind", TOBIAS = "human:tobias-renner";
const summary = sample.controls as unknown as ControlSummary;
const views = [sample.controlEyes, sample.controlReview, sample.controlSampling, sample.controlProof, sample.controlLimits] as unknown as ControlView[];
const [eyes, review, sampling, proof, limits] = views as [ControlView, ControlView, ControlView, ControlView, ControlView];
const answers: Answers = {
  "GET /api/governance/organisations": sample.organisations, [`GET ${BASE}`]: summary,
  ...Object.fromEntries(views.map((v) => [`GET ${BASE}/${v.id}`, v])),
};
const at = (id: string, rest = "") => `${BASE}/${encodeURIComponent(id)}${rest}`;
const act = (id: string) => fireEvent.change(screen.getByLabelText("You act as"), { target: { value: id } });
const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const click = (name: string | RegExp) => fireEvent.click(screen.getByRole("button", { name }));
const open = (x: ControlView, role?: string, more: Answers = {}) => { address.set(`/controls?control=${encodeURIComponent(x.id)}`); return show(<ControlScreen />, { ...answers, ...more }, role); };
beforeEach(() => address.set("/controls"));

test("the list answers both questions apart and never melts them into one word", async () => {
  show(<ControlScreen />, answers);
  const table = within(await screen.findByRole("region", { name: "All controls" }));
  for (const c of summary.controls) {
    const row = within(table.getByRole("button", { name: c.name }).closest("tr")!);
    expect(row.getByText(c.design.says)).toBeInTheDocument();
    expect(row.getByText(c.operation.says)).toBeInTheDocument();
    expect(row.getByText(c.counts ? "yes" : "no")).toBeInTheDocument();
  }
});

test("incomplete evidence is not called a failure, and says who does what next", async () => {
  open(review);
  const now = within(await screen.findByRole("group", { name: "Operation" }));
  expect(now.getByText("Not concluded: the evidence is incomplete")).toBeInTheDocument();
  expect(now.getByText(/^Jonas Feld: provide the missing part/)).toBeInTheDocument();
  expect(screen.getByText(/That does not mean that it fails/)).toBeInTheDocument();
  expect(screen.getByText("14 of 22 accounts were reviewed. Nothing says what happened to the other 8", { exact: false })).toBeInTheDocument();
});

test("a working control says so, and a viewer gets no buttons", async () => {
  open(eyes, "viewer");
  expect(await screen.findByText("Both are shown, so a risk may be rated lower because of it.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Test the operation" })).not.toBeInTheDocument();
  expect(screen.queryByLabelText("You act as")).not.toBeInTheDocument();
});

test("a test of the operation shows the server's conclusion before it is handed in", async () => {
  const failed = { ...proof.operation, why: ["3 of 22 went wrong"], next: null };
  const asked = open(review, "analyst", { [`POST ${BASE}/${review.id}/tests/preview`]: failed, [`POST ${BASE}/${review.id}/tests`]: review });
  await screen.findByRole("heading", { level: 1, name: review.name });
  act(TOBIAS);
  click("Test the operation");
  expect(screen.getByText("Fill in the rest first.")).toBeInTheDocument();
  type("How did you test it?", "inspection"); type("What exactly did you do?", "Compared"); type("What did you find?", "Three are missing");
  type("Period from", "2026-07-01"); type("Period to", "2026-09-30"); type("How many cases were there?", "22");
  type("Looked at, as intended", "19"); type("Looked at, went wrong", "3");
  fireEvent.click(screen.getByLabelText(/^Access review Q3 2026/));
  expect(await screen.findByText("3 of 22 went wrong")).toBeInTheDocument();
  click("Hand in this test");
  await waitFor(() => expect(sentBodies(asked, at(review.id, "/tests"))).toEqual([{
    aspect: "operation", way: "inspection", procedure: "Compared", finding: "Three are missing", period_start: "2026-07-01", period_end: "2026-09-30",
    population: 22, passed: 19, failed: 3, unknown: 0, evidence: ["evidence:access-review-q3"], acting: TOBIAS }]));
});

test("all five questions about the design need an answer and a reason", async () => {
  const asked = open(limits, "analyst", { [`POST ${BASE}/${limits.id}/tests/preview`]: eyes.design, [`POST ${BASE}/${limits.id}/tests`]: limits });
  await screen.findByRole("heading", { level: 1, name: limits.name });
  expect(screen.getByRole("button", { name: "Put it into operation" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: "Test the operation" })).not.toBeInTheDocument(); // it is only planned
  act(TOBIAS);
  click("Test the design");
  type("How did you test it?", "inspection"); type("What exactly did you do?", "Read it"); type("What did you find?", "Suited");
  const questions = Object.values(summary.standard.questions);
  for (const q of questions.slice(0, 4)) type(q, "yes");
  expect(screen.getByText("Fill in the rest first.")).toBeInTheDocument();
  type(questions[4]!, "unknown");
  screen.getAllByLabelText("How do you know?").forEach((f, i) => fireEvent.change(f, { target: { value: `reason ${i}` } }));
  click("Hand in this test");
  await waitFor(() => expect(sentBodies(asked, at(limits.id, "/tests"))).toHaveLength(1));
  const sent = sentBodies(asked, at(limits.id, "/tests"))[0] as { answers: Record<string, unknown> };
  expect(Object.keys(sent.answers)).toEqual(Object.keys(summary.standard.questions));
  expect(sent.answers.trace).toEqual({ answer: "unknown", reason: "reason 4" });
});

test("a file is sent with its content, and one that is too large is not sent at all", async () => {
  const asked = open(review, "analyst", { [`POST ${BASE}/evidence/evidence:access-review-q3/submissions`]: review });
  await screen.findByRole("heading", { level: 1, name: review.name });
  act(JONAS);
  click("Hand in: Access review Q3 2026");
  type("What does it contain?", "All 22");
  const field = screen.getByLabelText(/^A file/);
  fireEvent.change(field, { target: { files: [new File(["x".repeat(summary.standard.largest_file + 1)], "big.txt")] } });
  expect(await screen.findByText(/is larger than 600 kB/)).toBeInTheDocument();
  fireEvent.change(field, { target: { files: [new File(["account;decision"], "review.csv")] } });
  await waitFor(() => expect(screen.getByLabelText("Or where the original is")).not.toBeRequired());
  click("Hand it in");
  await waitFor(() => expect(sentBodies(asked, `${BASE}/evidence/${encodeURIComponent("evidence:access-review-q3")}/submissions`)).toEqual([
    { content: "All 22", reference: null, file_name: "review.csv", file: btoa("account;decision"), acting: JONAS }]));
});

test("a waiting test names who may confirm it, and a refusal by the server is shown", async () => {
  const id = sampling.tests.find((t) => t.confirmed === null)!.id;
  open(sampling, "analyst", { [`POST ${BASE}/tests/${id}/decision`]: Response.json({ detail: "Jonas Feld may not decide on this test" }, { status: 422 }) });
  await screen.findByRole("heading", { name: "A test of the design waits to be confirmed" });
  expect(screen.getByText("Can be decided by Amara Diallo.")).toBeInTheDocument();
  act(JONAS);
  click("Confirm: the test of the design");
  expect(screen.getByText("Jonas Feld may not decide this, so the server will refuse.")).toBeInTheDocument();
  type(/^Why\?/, "x"); click("Confirm it");
  expect(await screen.findByRole("alert")).toHaveTextContent("may not decide on this test");
});

test("accepting evidence needs the day until which it counts", async () => {
  const e = sampling.evidence[0]!;
  const asked = open(sampling, "analyst", { [`POST ${BASE}/evidence/${e.id}/decision`]: sampling });
  await screen.findByRole("heading", { level: 1, name: sampling.name });
  act(AMARA);
  click(`Decide: ${e.name}`);
  expect(screen.queryByLabelText("It counts until")).not.toBeInTheDocument();
  type("What do you decide?", "accepted"); type("It counts until", "2027-01-31"); type(/^Why\?/, "Complete");
  click("Decide this");
  await waitFor(() => expect(sentBodies(asked, `${BASE}/evidence/${encodeURIComponent(e.id)}/decision`)).toEqual([
    { outcome: "accepted", valid_until: "2027-01-31", reason: "Complete", acting: AMARA }]));
});

test("a failed test without an issue offers to raise one, with an owner and a date", async () => {
  const t = proof.tests.find((x) => x.deficient)!;
  const asked = open(proof, "analyst", { [`POST ${BASE}/tests/${t.id}/issue`]: proof });
  await screen.findByRole("heading", { level: 1, name: proof.name });
  expect(screen.getByText("It was shown not to work, so no risk may be rated lower because of it.")).toBeInTheDocument();
  act(AMARA);
  click(/^Raise an issue/);
  expect(screen.getByLabelText("What is wrong?")).toHaveValue(t.finding);
  type("Short name", "Late"); type("How serious is it?", "medium"); type("Who puts it right?", SOFIA); type("Until when?", "2026-12-20"); type(/^Why\?/, "found");
  click("Raise this issue");
  await waitFor(() => expect(sentBodies(asked, `${BASE}/tests/${t.id}/issue`)).toEqual([
    { name: "Late", description: t.finding, severity: "medium", owner: SOFIA, due: "2026-12-20", reason: "found", acting: AMARA }]));
});

test("a repaired issue says what is missing, and can be closed only when nothing is", async () => {
  const base = review.issues[0]!;
  const waiting = { ...base, status: "awaiting-validation", may_repair: [], repaired: "Done", repaired_by: "Jonas Feld", repaired_on: "2026-12-01" };
  const shown = (obstacles: string[]) => ({ ...review, issues: [{ ...waiting, obstacles, closers: [{ id: AMARA, name: "Amara Diallo" }] }] });
  open(review, "analyst", { [`GET ${BASE}/${review.id}`]: shown(["it has not been tested since"]) });
  expect(await screen.findByText("it has not been tested since")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: `Close it: ${base.name}` })).not.toBeInTheDocument();
});
