import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { EvidenceRoom } from "@/components/evidence-room";
import { ResearchLab } from "@/components/research";
import * as sample from "@/samples";
import { show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const answers = { "GET /api/findings": sample.findings, "GET /api/findings/1": sample.finding, "GET /api/ledger/verify": sample.verify };
beforeEach(() => address.set("/evidence"));

test("the ledger is checked first, and an altered one is not called intact", async () => {
  show(<EvidenceRoom />, { ...answers, "GET /api/ledger/verify?expected_head=old-hash": { ...sample.verify, intact: false, message: "the last hash is not the expected one" } });
  expect(await screen.findByText(/Intact:/)).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText(/hash you saved/), "old-hash");
  await userEvent.click(screen.getByRole("button", { name: "Check again" }));
  expect(await screen.findByText(/Altered: the last hash/)).toBeInTheDocument();
});

test("a finding keeps observed, calculated and simulated statements apart", async () => {
  show(<EvidenceRoom />, answers);
  await userEvent.click(await screen.findByRole("button", { name: /ledger-sweeper/ }));
  const part = (name: string) => within(screen.getByRole("heading", { name }).closest("section")!);
  await screen.findByRole("heading", { name: "What the records and logs show" });
  expect(part("What the records and logs show").getByText("observed")).toBeInTheDocument();
  expect(part("What the rehearsal showed").getByText("simulated")).toBeInTheDocument();
  expect(part("What the rehearsal showed").getByText(sample.containment.recommendation.action)).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "What was only deduced" })).toBeNull(); // nothing was, so it says nothing
});

test("a recorded project assessment is shown with its gates", async () => {
  address.set("/evidence?entry=2");
  show(<EvidenceRoom />, { ...answers, "GET /api/findings/2": { ...sample.finding, seq: 2, payload: { ...sample.finding.payload, finding: sample.assessment } } });
  expect(await screen.findByText(sample.assessment.gates[0]!.title)).toBeInTheDocument();
});

test("an entry downloads exactly as the ledger holds it", async () => {
  address.set("/evidence?entry=1");
  show(<EvidenceRoom />, answers);
  let saved: Blob | undefined;
  Object.assign(URL, { createObjectURL: (b: Blob) => { saved = b; return "blob:test"; }, revokeObjectURL: () => {} });
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  await userEvent.click(await screen.findByRole("button", { name: "Download as JSON" }));
  expect(click).toHaveBeenCalledOnce();
  const text = await new Promise<string>((done) => { const r = new FileReader(); r.onload = () => done(String(r.result)); r.readAsText(saved!); });
  expect(JSON.parse(text)).toEqual(sample.finding);
});

test("the research lab claims no results", () => {
  render(<ResearchLab />);
  expect(screen.getAllByText("pending")).toHaveLength(10);
  expect(screen.queryByRole("button")).toBeNull();
});
