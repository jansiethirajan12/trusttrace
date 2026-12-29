import { cleanup, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { EvidenceRoom } from "@/components/evidence-room";
import * as sample from "@/samples";
import { show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const answers = { "GET /api/findings": sample.findings, "GET /api/findings/1": sample.finding, "GET /api/ledger/verify": sample.verify,
  "GET /api/snapshots/verify": sample.records };
beforeEach(() => address.set("/evidence"));

test("the ledger is checked first, and an altered one is not called intact", async () => {
  show(<EvidenceRoom />, { ...answers, "GET /api/ledger/verify?expected_head=old-hash": { ...sample.verify, intact: false, message: "the last hash is not the expected one" } });
  expect(await screen.findByText(/Intact:/)).toBeInTheDocument();
  await userEvent.type(screen.getByLabelText(/hash you saved/), "old-hash");
  await userEvent.click(screen.getByRole("button", { name: "Check again" }));
  expect(await screen.findByText(/Altered: the last hash/)).toBeInTheDocument();
});

test("altered source records are named, and what cannot be checked is not called intact", async () => {
  show(<EvidenceRoom />, { ...answers, "GET /api/snapshots/verify": [{ label: "a", intact: false, message: "ALTERED: it differs" }, { label: "b", intact: null, message: "cannot be checked" }] });
  expect(await screen.findByText(/ALTERED/)).toHaveClass("text-danger");
  expect(screen.getByText("cannot be checked")).not.toHaveClass("text-observed");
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

test("the business impact is shown, and an older entry without it still opens", async () => {
  address.set("/evidence?entry=1");
  show(<EvidenceRoom />, answers);
  const term = await screen.findByText("Data it could read");
  const impact = sample.finding.payload.finding.simulated.business_impact;
  for (const d of impact.data_exposed) expect(term.nextElementSibling).toHaveTextContent(`${d.id} ${d.data_class}`);
  cleanup();
  const old = structuredClone(sample.finding) as { payload: { finding: { simulated: { business_impact?: unknown } } } };
  delete old.payload.finding.simulated.business_impact;
  show(<EvidenceRoom />, { ...answers, "GET /api/findings/1": old });
  expect(await screen.findByRole("heading", { name: "What the rehearsal showed" })).toBeInTheDocument();
  expect(screen.queryByText("Data it could read")).toBeNull();
});

test("a recorded project assessment is shown with its gates", async () => {
  address.set("/evidence?entry=2");
  show(<EvidenceRoom />, { ...answers, "GET /api/findings/2": { ...sample.finding, seq: 2, payload: { ...sample.finding.payload, finding: sample.assessment } } });
  expect(await screen.findByText(sample.assessment.gates[0]!.title)).toBeInTheDocument();
});

test.each(["pdf", "json"])("the investigation package downloads as %s, unchanged", async (format) => {
  address.set("/evidence?entry=1");
  const asked = show(<EvidenceRoom />, { ...answers, [`GET /api/findings/1/package?format=${format}`]: new Response("the file") });
  let saved: Blob | undefined;
  Object.assign(URL, { createObjectURL: (b: Blob) => { saved = b; return "blob:test"; }, revokeObjectURL: () => {} });
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  await userEvent.click(await screen.findByRole("button", { name: `Download as ${format.toUpperCase()}` }));
  await vi.waitFor(() => expect(click).toHaveBeenCalledOnce());
  expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe(`trusttrace-package-1.${format}`);
  expect(saved!.size).toBe("the file".length);
  expect(asked.mock.calls.some(([url]) => url.endsWith(`format=${format}`))).toBe(true);
  click.mockRestore();
});

test("a failed download is explained and saves nothing", async () => {
  address.set("/evidence?entry=1");
  show(<EvidenceRoom />, answers);
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  await userEvent.click(await screen.findByRole("button", { name: "Download as PDF" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/nothing at/);
  expect(click).not.toHaveBeenCalled();
  click.mockRestore();
});
