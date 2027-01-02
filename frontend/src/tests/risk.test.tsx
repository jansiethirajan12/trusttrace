import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { RiskScreen } from "@/components/risk/risks";
import * as sample from "@/samples";
import type { RiskSummary, RiskView } from "@/lib/types";
import { sentBodies, show, type Answers } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const BASE = "/api/governance/halden-bank/risks";
const AGENT = "risk:agent-excess-access", JONAS = "human:jonas-feld", AMARA = "human:amara-diallo", SOFIA = "human:sofia-lind";
const summary = sample.risks as unknown as RiskSummary;
const views = [sample.riskAgent, sample.riskAdmins, sample.riskData, sample.riskCloud, sample.riskDormant, sample.riskRelease, sample.riskMessages] as unknown as RiskView[];
const [agent, admins, data, cloud, dormant, release, messages] = views as [RiskView, RiskView, RiskView, RiskView, RiskView, RiskView, RiskView];
const answers: Answers = {
  "GET /api/governance/organisations": sample.organisations, [`GET ${BASE}`]: summary,
  ...Object.fromEntries(views.map((v) => [`GET ${BASE}/${v.id}`, v])),
};
const at = (id: string, rest = "") => `${BASE}/${encodeURIComponent(id)}${rest}`;
const act = (id: string) => fireEvent.change(screen.getByLabelText("You act as"), { target: { value: id } });
const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const open = (x: RiskView, role?: string, more: Answers = {}) => { address.set(`/risk?risk=${encodeURIComponent(x.id)}`); return show(<RiskScreen />, { ...answers, ...more }, role); };
beforeEach(() => address.set("/risk"));

test("the list shows both ratings and the limit, and never calls an unrated risk small", async () => {
  show(<RiskScreen />, answers);
  const table = within(await screen.findByRole("region", { name: "All risks" }));
  for (const r of summary.risks) expect(table.getByRole("button", { name: r.name })).toBeInTheDocument();
  const row = (x: RiskView) => within(table.getByRole("button", { name: x.name }).closest("tr")!);
  expect(row(dormant).getAllByText("not rated")).toHaveLength(2);
  expect(row(release).queryByText("above the limit")).not.toBeInTheDocument();
  expect(row(agent).getByText("above the limit")).toBeInTheDocument();
  expect(row(messages).getByText("acceptance ended on 20 Nov 2026")).toBeInTheDocument();
});

test("an access finding that no risk covers can become one, and nothing is made up for it", async () => {
  const asked = show(<RiskScreen />, { ...answers, [`POST ${BASE}`]: dormant }, "analyst");
  const loose = summary.concerns.find((c) => c.question.rule === "access-after-leaving")!;
  fireEvent.click(await screen.findByRole("button", { name: `Register a risk from: ${loose.question.name}, ${loose.question.what}` }));
  expect(screen.getByLabelText("Because of")).toHaveValue(loose.question.what);
  expect(screen.getByLabelText("This could happen")).toHaveValue("");
  act(JONAS);
  type("Name", "Rights after leaving"); type(/^Id, starting/, "risk:old-rights"); type("This could happen", "b"); type("Which would mean", "c");
  type("Who answers for it?", SOFIA); type(/^Why\?/, "found in access");
  fireEvent.click(screen.getByRole("button", { name: "Register this risk" }));
  await waitFor(() => expect(sentBodies(asked, BASE)).toEqual([expect.objectContaining({
    acting: JONAS, id: "risk:old-rights", affects: [loose.question.record], owner: SOFIA, category: "identity-and-access", source: `Access Governance: ${loose.question.what}` })]));
});

test("a risk explains its rating, and keeps judgement and calculation apart", async () => {
  open(admins);
  expect(await screen.findByRole("heading", { level: 3, name: "What people judged" })).toBeInTheDocument();
  for (const line of admins.current!.why) expect(screen.getAllByText(line).length).toBeGreaterThan(0);
  const matrix = within(screen.getByRole("region", { name: "Risk matrix" }));
  expect(matrix.getByText("before").closest("td")).toHaveTextContent(admins.current!.inherent);
  expect(matrix.getByText("after").closest("td")).toHaveTextContent(admins.current!.residual);
});

test("a rating that is out of date stays visible, with what would come out today", async () => {
  open(data);
  expect(await screen.findByRole("heading", { name: "This rating is out of date" })).toBeInTheDocument();
  for (const o of data.now!.outdated) expect(screen.getByText(o)).toBeInTheDocument();
  expect(screen.getByText("The same judgements would give high today. Nobody has confirmed that.")).toBeInTheDocument();
});

test("an acceptance that has ended is not shown as a solution", async () => {
  open(messages);
  expect(await screen.findByText("Nobody accepts it any more, and it is as big as before.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Close it" })).toBeDisabled();
  for (const o of messages.obstacles) expect(screen.getByText(o)).toBeInTheDocument();
});

test("an assessment shows the calculation of the server before it is handed in", async () => {
  const preview = { inherent: "high", residual: "moderate", why: ["Calculated by the server."] };
  const asked = open(agent, "analyst", { [`POST ${BASE}/${AGENT}/preview`]: preview, [`POST ${BASE}/${AGENT}/assessments`]: agent });
  fireEvent.click(await screen.findByRole("button", { name: "Assess it again" }));
  const control = screen.getByLabelText(/^Sample check of agent conversations/);
  expect(within(control).queryByRole("option", { name: "Works as intended" })).not.toBeInTheDocument();
  type("Likelihood", "2");
  expect(await screen.findByText("Calculated by the server.")).toBeInTheDocument();
  act(JONAS);
  type("Why this likelihood?", "The rights are gone"); type("Why this impact?", "As before");
  fireEvent.click(screen.getByRole("button", { name: "Hand in this assessment" }));
  await waitFor(() => expect(sentBodies(asked, at(AGENT, "/assessments"))).toEqual([{
    acting: JONAS, scenario: agent.current!.scenario, likelihood: 2, likelihood_reason: "The rights are gone", impacts: agent.current!.impacts, impact_reason: "As before",
    controls: { "control:conversation-sampling": { conclusion: "not-shown", reason: "" } } }]));
});

test("accepting says who may do it, for how long, and that it solves nothing", async () => {
  const asked = open(agent, "analyst", { [`POST ${BASE}/${AGENT}/treatments`]: agent });
  fireEvent.click(await screen.findByRole("button", { name: "Propose what to do" }));
  type("What should be done?", "accept");
  expect(screen.getByText(/can be accepted by Technology Risk, for 60 days at most\. It stays as big as it is/)).toBeInTheDocument();
  expect(screen.getByLabelText("Until, at the latest")).toHaveAttribute("max", "2027-01-30");
  act(SOFIA);
  type("Why is it acceptable for now?", "The limits come in January"); type("Until, at the latest", "2027-01-15");
  fireEvent.click(screen.getByRole("button", { name: "Propose this" }));
  await waitFor(() => expect(sentBodies(asked, at(AGENT, "/treatments"))).toEqual([{ acting: SOFIA, kind: "accept", plan: "The limits come in January", until: "2027-01-15" }]));
});

test("a waiting rating names who may confirm it, and warns everybody else", async () => {
  const asked = open(cloud, "analyst", { [`POST ${BASE}/assessments/${cloud.waiting!.id}/decision`]: cloud });
  fireEvent.click(await screen.findByRole("button", { name: "Confirm: the new rating" }));
  act("human:henrik-solberg");
  expect(screen.getByText(/Henrik Solberg may not decide this/)).toBeInTheDocument();
  act(AMARA);
  expect(screen.queryByText(/may not decide this/)).not.toBeInTheDocument();
  type(/^Why\?/, "agrees with the contract");
  fireEvent.click(screen.getByRole("button", { name: "Confirm it" }));
  await waitFor(() => expect(sentBodies(asked, `${BASE}/assessments/${cloud.waiting!.id}/decision`)).toEqual([{ acting: AMARA, agree: true, reason: "agrees with the contract" }]));
});

test("work that is done is reported with a note, and overdue work is marked", async () => {
  const action = admins.treatment!.actions[0]!;
  const asked = open(admins, "analyst", { [`POST ${BASE}/actions/${action.id}/done`]: admins });
  expect(await screen.findByText("overdue")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: `Done: ${action.what}` }));
  act(JONAS);
  type(/^Why\?/, "all 8 were reviewed");
  fireEvent.click(screen.getByRole("button", { name: "Say that it is done" }));
  await waitFor(() => expect(sentBodies(asked, `${BASE}/actions/${action.id}/done`)).toEqual([{ acting: JONAS, evidence: null, reason: "all 8 were reviewed" }]));
});

test("a viewer reads everything and is offered no step", async () => {
  open(agent, "viewer");
  expect(await screen.findByRole("heading", { name: "How big it is" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Assess it again" })).not.toBeInTheDocument();
  expect(screen.queryByLabelText("You act as")).not.toBeInTheDocument();
});

test("a closed risk offers only a new assessment, which would open it again", async () => {
  open({ ...release, status: "closed", obstacles: ["it is already closed"] }, "analyst", { [`GET ${BASE}/${release.id}`]: { ...release, status: "closed", obstacles: ["it is already closed"] } });
  expect(await screen.findByText(/As soon as the new rating is confirmed, the risk is open again/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Assess it again" })).toBeEnabled();
  expect(screen.queryByRole("button", { name: "Propose what to do" })).not.toBeInTheDocument();
});

test("an organisation without a method says so", async () => {
  show(<RiskScreen />, { ...answers, [`GET ${BASE}`]: { ...summary, methods: [], risks: [], questions: [] } });
  expect(await screen.findByText(/has no method yet/)).toBeInTheDocument();
});

test("the method is readable for all, and only an administrator can write a new version", async () => {
  show(<RiskScreen />, answers, "analyst");
  expect(await screen.findByText("Only an administrator can write a new version.")).toBeInTheDocument();
  expect(screen.getByText("Nobody may accept a risk rated critical.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Write a new version" })).not.toBeInTheDocument();
});

test("a new version keeps the matrix complete when a level is added", async () => {
  const asked = show(<RiskScreen />, { ...answers, [`POST ${BASE}/method/versions`]: summary }, "admin");
  fireEvent.click(await screen.findByRole("button", { name: "Write a new version" }));
  fireEvent.click(screen.getByRole("button", { name: "Add a higher impact" }));
  type("Name of impact 6", "ruinous"); type("Meaning of impact 6", "The bank ends");
  type("Rating for likelihood 1, impact 6", "high"); type("Works as intended lowers by", "1");
  const form = screen.getByRole("button", { name: "Publish version 3" }).closest("form")!;
  fireEvent.change(within(form).getByLabelText(/^Why\?/), { target: { value: "one more level" } });
  fireEvent.click(within(form).getByRole("button", { name: "Publish version 3" }));
  await waitFor(() => expect(sentBodies(asked, `${BASE}/method/versions`)).toHaveLength(1));
  const sent = sentBodies(asked, `${BASE}/method/versions`)[0] as { based_on: number; body: RiskSummary["methods"][0]["body"] };
  expect(sent.based_on).toBe(2);
  expect(sent.body.matrix.map((row) => row.length)).toEqual([6, 6, 6, 6, 6]);
  expect(sent.body.matrix[0]![5]).toBe("high");
  expect(sent.body.lowers).toEqual({ effective: 1, partly: 1 });
});
