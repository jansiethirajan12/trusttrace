import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { RegisterScreen } from "@/components/register/register";
import * as sample from "@/samples";
import type { GovernanceModel, RegisterRecord, RegisterSummary } from "@/lib/types";
import { sentBodies, show, type Answers } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const BASE = "/api/governance/halden-bank";
const LEDGER = `${BASE}/records/app:core-ledger`;
const sent = (path: string) => path.replaceAll(/records\/([^/]+)/g, (_, id: string) => `records/${encodeURIComponent(id)}`);
const register = sample.register as unknown as RegisterSummary;
const ledger = sample.application as unknown as RegisterRecord;
const trace = sample.applicationTrace;
const answers: Answers = {
  "GET /api/governance/organisations": sample.organisations, "GET /api/governance/model": sample.model as GovernanceModel,
  [`GET ${BASE}/records`]: register, [`GET ${LEDGER}`]: ledger, [`GET ${LEDGER}/trace`]: trace,
};
const open = (role?: string, more: Answers = {}) => { address.set("/register?record=app%3Acore-ledger"); return show(<RegisterScreen />, { ...answers, ...more }, role); };
const reason = (text: string) => fireEvent.change(screen.getByLabelText(/^Why\?/), { target: { value: text } });
beforeEach(() => address.set("/register"));

test("the start page shows every open question and says that missing is not failed", async () => {
  show(<RegisterScreen />, answers);
  expect(await screen.findByRole("heading", { name: `${register.questions.length} open questions` })).toBeInTheDocument();
  for (const q of register.questions) expect(screen.getAllByText(q.what).length).toBeGreaterThan(0);
  expect(screen.getByText(/That is not the same as a failure/)).toBeInTheDocument();
  expect(screen.getByText(/Halden Bank is fictional/)).toBeInTheDocument();
});

test("records are found by kind and by name, and opening one changes the address", async () => {
  show(<RegisterScreen />, answers);
  const list = within(await screen.findByRole("complementary", { name: "Records" }));
  fireEvent.change(list.getByLabelText("Kind of record"), { target: { value: "risk" } });
  expect(list.getAllByRole("listitem")).toHaveLength(register.counts.risk!);
  fireEvent.change(list.getByLabelText("Find a record"), { target: { value: "no such thing" } });
  expect(list.getByText("No record matches.")).toBeInTheDocument();
  fireEvent.change(list.getByLabelText("Kind of record"), { target: { value: "" } });
  fireEvent.change(list.getByLabelText("Find a record"), { target: { value: "core ledger" } });
  fireEvent.click(list.getByRole("button", { name: "Core Ledger" }));
  expect(address.get()).toBe("/register?record=app%3Acore-ledger");
  expect(await screen.findByRole("heading", { level: 1, name: "Core Ledger" })).toBeInTheDocument();
});

test("a record shows its owners over time, with and without an approval", async () => {
  open();
  expect(await screen.findByText(/Nora Aziz, 1 Jan 2026 until 1 Aug 2026.*No approval on record/)).toBeInTheDocument();
  expect(screen.getByText(/Henrik Solberg, since 1 Aug 2026: Nora Aziz left the bank.*Approved by Elin Sandvik/)).toBeInTheDocument();
});

test("a role that nobody fills is named", async () => {
  open("viewer", { [`GET ${LEDGER}`]: { ...ledger, owners: [] } });
  expect(await screen.findAllByText("nobody is on record")).toHaveLength(ledger.roles.length);
});

test("a route that rests on a guess says so, in the list and in the steps", async () => {
  open();
  const uncertain = trace.could_affect.find((x) => !x.certain)!;
  fireEvent.click(await screen.findByRole("button", { name: `${uncertain.name} (rests on a guess)` }));
  const route = within(screen.getByRole("region", { name: `Route to ${uncertain.name}` }));
  expect(route.getByText(/\(a guess\)/)).toBeInTheDocument();
  expect(screen.getByText(/not that anything has happened/)).toBeInTheDocument();
});

test("only what was changed is sent, with the version it is based on", async () => {
  const asked = open("analyst", { [`POST ${LEDGER}/changes`]: ledger });
  fireEvent.click(await screen.findByRole("button", { name: "Edit the text" }));
  fireEvent.change(screen.getByLabelText("Criticality"), { target: { value: "high" } });
  reason("reviewed");
  fireEvent.click(screen.getByRole("button", { name: "Save the change" }));
  await waitFor(() => expect(sentBodies(asked, sent(`${LEDGER}/changes`))).toEqual([{ version: ledger.version, values: { criticality: "high" }, reason: "reviewed" }]));
  await waitFor(() => expect(screen.queryByRole("button", { name: "Save the change" })).not.toBeInTheDocument());
});

test("a refusal is explained and the form stays open", async () => {
  const no = Response.json({ detail: "somebody changed this record in the meantime" }, { status: 409 });
  open("analyst", { [`POST ${LEDGER}/changes`]: no });
  fireEvent.click(await screen.findByRole("button", { name: "Edit the text" }));
  reason("x");
  fireEvent.click(screen.getByRole("button", { name: "Save the change" }));
  expect(await screen.findByText("somebody changed this record in the meantime")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Save the change" })).toBeInTheDocument();
});

test("a connection that cannot be ended is not reported as ended", async () => {
  const link = ledger.links[0]!;
  open("analyst", { [`POST ${BASE}/links/${link.id}/end`]: Response.json({ detail: "this connection has already ended" }, { status: 409 }) });
  fireEvent.click(await screen.findByRole("button", { name: `End: ${link.sentence}` }));
  reason("x");
  fireEvent.click(screen.getByRole("button", { name: "End this connection" }));
  expect(await screen.findByText("this connection has already ended")).toBeInTheDocument();
});

test("connecting against the direction of the sentence still sends it the right way round", async () => {
  const asked = open("analyst", { [`POST ${BASE}/links`]: ledger });
  fireEvent.click(await screen.findByRole("button", { name: "Connect it" }));
  const connection = screen.getByLabelText<HTMLSelectElement>("Connection");
  const mitigated = [...connection.options].find((o) => o.text === "… (control) is performed on Core Ledger")!;
  fireEvent.change(connection, { target: { value: mitigated.value } });
  fireEvent.change(screen.getByLabelText("Which control?"), { target: { value: "control:release-approval" } });
  reason("also here");
  fireEvent.click(screen.getByRole("button", { name: "Connect" }));
  await waitFor(() => expect(sentBodies(asked, `${BASE}/links`)).toEqual([
    { source: "control:release-approval", relation: "covers", target: "app:core-ledger", basis: "declared", reason: "also here" }]));
});

test("somebody who has left is not offered as an owner", async () => {
  open();
  fireEvent.click(await screen.findByRole("button", { name: "Name an owner" }));
  const people = within(screen.getByLabelText("New owner"));
  expect(people.getByRole("option", { name: "Priya Nair" })).toBeInTheDocument();
  expect(people.queryByRole("option", { name: "Nora Aziz" })).not.toBeInTheDocument();
});

test("a new record is asked for by kind, and decisions cannot be typed in", async () => {
  const asked = show(<RegisterScreen />, { ...answers, [`POST ${BASE}/records`]: ledger });
  fireEvent.change(await screen.findByLabelText("Kind"), { target: { value: "exception" } });
  expect(screen.queryByLabelText(/Approved by/)).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Kind"), { target: { value: "service" } });
  fireEvent.change(screen.getByLabelText("Id, starting with service:"), { target: { value: "service:cards" } });
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Cards" } });
  fireEvent.change(screen.getByLabelText("What it does"), { target: { value: "Card payments" } });
  fireEvent.change(screen.getByLabelText("Criticality"), { target: { value: "high" } });
  reason("new service");
  fireEvent.click(screen.getByRole("button", { name: "Register business service" }));
  await waitFor(() => expect(sentBodies(asked, `${BASE}/records`)).toEqual([
    { kind: "service", id: "service:cards", name: "Cards", values: { description: "Card payments", criticality: "high" }, reason: "new service" }]));
  await waitFor(() => expect(address.get()).toBe("/register?record=service%3Acards"));
});

test("viewers can read but are offered no change", async () => {
  open("viewer");
  expect(await screen.findByText("Your role can read results but not start this.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Edit the text" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^End:/ })).not.toBeInTheDocument();
});

test("without a bank, the screen says how to store it", async () => {
  show(<RegisterScreen />, { ...answers, "GET /api/governance/organisations": [] });
  expect(await screen.findByText(/manage seed-bank/)).toBeInTheDocument();
});
