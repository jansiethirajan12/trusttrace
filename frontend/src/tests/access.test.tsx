import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { AccessScreen } from "@/components/access/access";
import * as sample from "@/samples";
import type { AccessPlan, AccessSummary, AccessView } from "@/lib/types";
import { sentBodies, show, type Answers } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const BASE = "/api/governance/halden-bank/access";
const PRIYA = "human:priya-nair", KATYA = "human:katya-moreno", AGENT = "agent:customer-assist";
const summary = sample.access as unknown as AccessSummary;
const agent = sample.accessIdentity as unknown as AccessView;
const plan = sample.accessPlan as unknown as AccessPlan;
const priya: AccessView = { ...agent, id: PRIYA, name: "Priya Nair", type: "employee", questions: [], requests: [], reviews: [], passed: [], can: [], conflicts: [] };
const answers: Answers = {
  "GET /api/governance/organisations": sample.organisations, [`GET ${BASE}`]: summary,
  [`GET ${BASE}/identities/${AGENT}`]: agent, [`GET ${BASE}/identities/${PRIYA}`]: priya,
  [`GET ${BASE}/identities/${PRIYA}/plan?role=role:platform-operations`]: plan,
};
const at = (path: string) => path.replace(/identities\/([^/]+)/, (_, id: string) => `identities/${encodeURIComponent(id)}`);
const act = (id: string) => fireEvent.change(screen.getByLabelText("You act as"), { target: { value: id } });
const why = (text: string) => fireEvent.change(screen.getByLabelText(/^Why\?/), { target: { value: text } });
const open = (who: string, role?: string, more: Answers = {}) => { address.set(`/access?who=${encodeURIComponent(who)}`); return show(<AccessScreen />, { ...answers, ...more }, role); };
beforeEach(() => address.set("/access"));

test("the overview shows everything that does not fit, what waits, and the rules", async () => {
  show(<AccessScreen />, answers);
  expect(await screen.findByRole("heading", { name: `${summary.questions.length} things do not fit` })).toBeInTheDocument();
  for (const q of summary.questions) expect(screen.getAllByText(q.what).length).toBeGreaterThan(0);
  expect(screen.getByText(/Nobody decides about their own access/)).toBeInTheDocument();
  expect(screen.getByText(/Halden Bank is fictional/)).toBeInTheDocument();
  expect(screen.getByText(/It started without an approval/)).toBeInTheDocument();
});

test("a viewer can read everything, and is offered no step", async () => {
  show(<AccessScreen />, answers, "viewer");
  await screen.findByRole("heading", { level: 1, name: "Access Governance" });
  expect(screen.queryByLabelText("You act as")).not.toBeInTheDocument();
  fireEvent.click(screen.getAllByRole("button", { name: /^Approve:/ })[0]!);
  expect(screen.getByRole("button", { name: "Approve this step" })).toBeDisabled();
});

test("a decision is sent with the person who takes it, and only after one was chosen", async () => {
  const asked = show(<AccessScreen />, { ...answers, [`POST ${BASE}/requests/2/decisions`]: summary.requests[0] }, "analyst");
  fireEvent.click(await screen.findByRole("button", { name: "Approve: Administer the Payments Hub for Henrik Solberg" }));
  expect(screen.getByRole("button", { name: "Approve this step" })).toBeDisabled();
  act("human:sofia-lind");
  expect(screen.getByText(/Sofia Lind cannot take one of the missing steps/)).toBeInTheDocument();
  act(KATYA);
  expect(screen.queryByText(/cannot take one of the missing steps/)).not.toBeInTheDocument();
  why("needed for the go-live");
  fireEvent.click(screen.getByRole("button", { name: "Approve this step" }));
  await waitFor(() => expect(sentBodies(asked, `${BASE}/requests/2/decisions`)).toEqual([{ approve: true, acting: KATYA, reason: "needed for the go-live" }]));
});

test("a review with open decisions cannot be closed", async () => {
  show(<AccessScreen />, answers, "analyst");
  expect(await screen.findByRole("button", { name: "Close this review" })).toBeDisabled();
  expect(screen.getByText(/2 decisions missing/)).toBeInTheDocument();
});

test("an agent shows through whom it can act, and why that is a problem", async () => {
  open(AGENT);
  const route = within(await screen.findByRole("group", { name: "Route of: Release a payment" }));
  expect(route.getByText("Katya Moreno")).toBeInTheDocument();
  expect(screen.getAllByText("Nobody creates and releases payments").length).toBeGreaterThan(0);
  expect(screen.getByText(/Create a payment and Release a payment are in one hand/)).toBeInTheDocument();
});

test("a move shows the whole plan before the button, and sends back its seal", async () => {
  const asked = open(PRIYA, "analyst", { [`POST ${BASE}/identities/${PRIYA}/changes`]: priya });
  fireEvent.change(await screen.findByLabelText("What changes for Priya Nair?"), { target: { value: "role:platform-operations" } });
  for (const title of ["Ends at once", "New, and needs an approval first", "Others lose this too"]) expect(await screen.findByRole("heading", { name: title })).toBeInTheDocument();
  expect(screen.getByText(/Nothing has changed yet/)).toBeInTheDocument();
  for (const i of plan.items) expect(screen.getByText(i.why)).toBeInTheDocument();
  act(KATYA);
  const form = screen.getByRole("button", { name: "Carry out this plan" }).closest("form")!;
  fireEvent.change(within(form).getByLabelText(/^Why\?/), { target: { value: "new job" } });
  fireEvent.click(within(form).getByRole("button"));
  await waitFor(() => expect(sentBodies(asked, at(`${BASE}/identities/${PRIYA}/changes`))).toEqual([{ seal: plan.seal, role: "role:platform-operations", acting: KATYA, reason: "new job" }]));
});

test("a leaver's plan names what is left behind", async () => {
  const leaving = sample.accessLeaving as unknown as AccessPlan;
  open(PRIYA, "analyst", { [`GET ${BASE}/identities/${PRIYA}/plan?leaving=true`]: leaving });
  fireEvent.change(await screen.findByLabelText("What changes for Priya Nair?"), { target: { value: "leaving" } });
  expect(await screen.findByRole("heading", { name: "Needs a new owner" })).toBeInTheDocument();
  for (const r of leaving.responsibilities) expect(screen.getByText(r)).toBeInTheDocument();
});

test("only people get emergency access, and it says what follows", async () => {
  const asked = open(PRIYA, "analyst", { [`POST ${BASE}/requests`]: priya });
  const choose = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
  await screen.findByLabelText("What is needed?");
  choose("What is needed?", "role:customer-service");
  expect(screen.queryByRole("option", { name: /^Emergency/ })).not.toBeInTheDocument();
  choose("What is needed?", "app:core-ledger#correct-booking");
  choose("For how long?", "emergency");
  expect(screen.getByText(/others decide whether it was justified/)).toBeInTheDocument();
  act(PRIYA);
  why("the settlement stands still");
  fireEvent.click(screen.getByRole("button", { name: "Start it now" }));
  await waitFor(() => expect(sentBodies(asked, `${BASE}/requests`)).toEqual([
    { identity: PRIYA, basis: "emergency", permission: "app:core-ledger#correct-booking", acting: PRIYA, reason: "the settlement stands still" }]));
});

test("in a real organisation nobody is played", async () => {
  show(<AccessScreen />, { ...answers, [`GET ${BASE}`]: { ...summary, may_choose: false, acting_as: KATYA } }, "analyst");
  expect(await screen.findByText("You act as Katya Moreno.")).toBeInTheDocument();
  expect(screen.queryByLabelText("You act as")).not.toBeInTheDocument();
});

test("what was passed on can be taken back, and the screen says who keeps it", async () => {
  const lent = agent.passed.find((p) => p.permission === "Release a payment")!;
  const asked = open(AGENT, "analyst", { [`POST ${BASE}/passed/${lent.id}/end`]: agent });
  fireEvent.click(await screen.findByRole("button", { name: "Take back: Release a payment" }));
  expect(screen.getByText(/Katya Moreno keeps it\. Customer Assist agent loses it at once/)).toBeInTheDocument();
  act(KATYA);
  const form = screen.getByRole("button", { name: "Take this back today" }).closest("form")!;
  fireEvent.change(within(form).getByLabelText(/^Why\?/), { target: { value: "not needed" } });
  fireEvent.click(within(form).getByRole("button"));
  await waitFor(() => expect(sentBodies(asked, `${BASE}/passed/${lent.id}/end`)).toEqual([{ acting: KATYA, reason: "not needed" }]));
});
