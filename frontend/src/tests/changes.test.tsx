import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { ChangeScreen } from "@/components/changes/changes";
import * as sample from "@/samples";
import { sentBodies, show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const PATH = "/api/projects/prj-cloud-settlement/assessment";
const answers = {
  "GET /api/projects": sample.projects, "GET /api/graph": sample.graph, [`GET ${PATH}`]: sample.assessment,
  [`POST ${PATH}`]: { seq: 2, hash: "abc" }, "POST /api/simulations/change": { ...sample.assessment, name: "Quick export" },
};
beforeEach(() => address.set("/changes"));

test("a stored project shows every gate and can be recorded", async () => {
  show(<ChangeScreen />, answers);
  await userEvent.click(await screen.findByRole("button", { name: /Move settlement to the cloud/ }));
  for (const g of sample.assessment.gates) expect(await screen.findByText(g.title)).toBeInTheDocument();
  expect(screen.getByText(`+${sample.assessment.impact.added_exposure}`)).toBeInTheDocument();
  const record = screen.getByRole("button", { name: "Record this assessment" });
  await vi.waitFor(() => expect(record).toBeEnabled());
  await userEvent.click(record);
  expect(await screen.findByRole("link", { name: /Evidence Room/ })).toHaveAttribute("href", "/evidence?entry=2");
});

test("your own plan is sent as the API expects, with approvals only where someone approved", async () => {
  const user = userEvent.setup();
  address.set("/changes?project=own");
  const asked = show(<ChangeScreen />, answers);
  await user.type(await screen.findByLabelText("Name"), "Quick export");
  expect(screen.getByRole("button", { name: "Assess this plan" })).toBeDisabled(); // an empty plan has nothing to assess
  await user.click(screen.getByRole("button", { name: "Add something new" }));
  await user.type(screen.getByLabelText(/^Id/), "svc:export");
  await user.click(screen.getByRole("button", { name: "Add a permission" }));
  await user.click(screen.getByRole("button", { name: "Add a permission" }));
  for (const [n, resource, approver] of [[1, "app:crm", "human:mara-lindqvist"], [2, "data:payroll", ""]] as const) {
    const row = within(screen.getByRole("group", { name: `New permissions ${n}` }));
    await user.type(row.getByLabelText("Who gets it"), "svc:export");
    await user.type(row.getByLabelText("On what"), resource);
    if (approver) await user.type(row.getByLabelText(/Approved by/), approver);
  }
  await user.click(screen.getByRole("button", { name: "Assess this plan" }));
  expect(await screen.findByRole("heading", { name: "Quick export" })).toBeInTheDocument();
  expect(sentBodies(asked, "/api/simulations/change")).toEqual([{
    name: "Quick export", kind: "permission-change",
    items: [{ id: "svc:export", type: "service_account", owner: null, purpose: "", runs_as: null }],
    permissions: [{ identity: "svc:export", resource: "app:crm", action: "read" }, { identity: "svc:export", resource: "data:payroll", action: "read" }],
    delegations: [], approvals: [{ identity: "svc:export", approver: "human:mara-lindqvist", scope: [{ resource: "app:crm", action: "read" }] }],
  }]);
});

test("a plan the API refuses keeps the form and says why", async () => {
  address.set("/changes?project=own");
  show(<ChangeScreen />, { ...answers, "POST /api/simulations/change": Response.json({ detail: "svc:nobody does not exist" }, { status: 422 }) });
  await userEvent.type(await screen.findByLabelText("Name"), "Broken");
  await userEvent.click(screen.getByRole("button", { name: "Add a delegation" }));
  await userEvent.type(screen.getByLabelText(/^Passes on/), "svc:nobody");
  await userEvent.type(screen.getByLabelText("To"), "svc:crm");
  await userEvent.click(screen.getByRole("button", { name: "Assess this plan" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("svc:nobody does not exist");
  expect(screen.getByLabelText("Name")).toHaveValue("Broken");
});
