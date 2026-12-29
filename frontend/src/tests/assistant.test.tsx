import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { ResearchAssistant } from "@/components/assistant";
import type { AssistantAnswer } from "@/lib/types";
import * as sample from "@/samples";
import { sentBodies, show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const ASK = "/api/assistant/answers";
const builtIn = { name: "built-in", is_model: false, leaves_computer: false };
const answers = {
  "GET /api/assistant": builtIn, "GET /api/overview": sample.overview, "GET /api/identities": sample.identities,
  [`POST ${ASK}`]: sample.assistant satisfies AssistantAnswer, "GET /api/evidence/dlg-01": sample.evidence,
};
beforeEach(() => address.set("/assistant?identity=agent:ledger-sweeper"));
const write = async () => userEvent.click(await screen.findByRole("button", { name: "Write it" }));

test("a statement leads to its facts and from there to the source record", async () => {
  const asked = show(<ResearchAssistant />, answers);
  await write();
  expect(sentBodies(asked, ASK)).toEqual([{ task: "briefing", identity: "agent:ledger-sweeper" }]);
  const told = sample.assistant.statements.find((s) => s.text.includes("#admin without approval"))!;
  const item = (await screen.findAllByText(told.text))[0]!.closest("li")!;
  await userEvent.click(within(item).getByText("rests on 1 fact"));
  await userEvent.click(within(item).getByRole("button", { name: "Open evidence dlg-01" }));
  expect(await screen.findByRole("dialog", { name: "Evidence dlg-01" })).toBeInTheDocument();
});

test("what the check stopped is crossed out and explained", async () => {
  show(<ResearchAssistant />, { ...answers, [`POST ${ASK}`]: { ...sample.assistant, writer: "small-model", withheld: [{ text: "It is safe.", reason: 'uses a word like "safe", which its facts do not' }] } });
  await write();
  expect((await screen.findByText("It is safe.")).tagName).toBe("S");
  expect(screen.getByText(/1 sentence did not match the facts/)).toBeInTheDocument();
});

test("without a model nobody is offered a free question; with one it is sent", async () => {
  show(<ResearchAssistant />, answers);
  expect(await screen.findByText(/without an AI model/)).toBeInTheDocument();
  expect(screen.queryByRole("option", { name: "Ask your own question" })).toBeNull();
});

test("a model on the internet is announced before anything is sent", async () => {
  const asked = show(<ResearchAssistant />, { ...answers, "GET /api/assistant": { name: "far-model", is_model: true, leaves_computer: true } });
  expect(await screen.findByText(/written by far-model. The facts are sent to its maker/)).toBeInTheDocument();
  await userEvent.selectOptions(screen.getByLabelText("What do you need?"), "question");
  expect(screen.getByRole("button", { name: "Write it" })).toBeDisabled();
  await userEvent.type(screen.getByLabelText("Your question"), "Who set this up?");
  await write();
  expect(sentBodies(asked, ASK)).toEqual([{ task: "question", identity: "agent:ledger-sweeper", question: "Who set this up?" }]);
});

test("a comparison needs a first date and ignores the chosen identity", async () => {
  const asked = show(<ResearchAssistant />, answers);
  await userEvent.selectOptions(await screen.findByLabelText("What do you need?"), "compare");
  expect(screen.getByRole("button", { name: "Write it" })).toBeDisabled();
  await userEvent.type(screen.getByLabelText("From"), "2026-08-01");
  await write();
  expect(sentBodies(asked, ASK)).toEqual([{ task: "compare", since: "2026-08-01T00:00:00Z", until: "2026-12-01T00:00:00Z" }]);
});

test("a viewer can read who writes, but not start it", async () => {
  show(<ResearchAssistant />, answers, "viewer");
  expect(await screen.findByText(/Your role can read results/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Write it" })).toBeDisabled();
});
