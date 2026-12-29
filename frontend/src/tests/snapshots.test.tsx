import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { SnapshotScreen } from "@/components/snapshots";
import * as sample from "@/samples";
import { show } from "./fake-api";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const [now, then] = sample.snapshots;
const path = (before: string, after: string) => `GET /api/snapshots/compare?before=${before}&after=${after}`;
const answers = { "GET /api/snapshots": sample.snapshots, [path(then!.label, now!.label)]: sample.comparison };

test("the two latest states are compared at once, and unapproved power is marked", async () => {
  show(<SnapshotScreen />, answers);
  const section = (await screen.findByRole("heading", { name: /gained or lost power/ })).closest("section")!;
  const first = within(section).getAllByRole("link")[0]!;
  expect(first).toHaveTextContent("agent:ledger-sweeper");
  expect(within(first.closest("li")!).getAllByText("not approved")).toHaveLength(3);
});

test("a permission that lost its approval is shown although nobody gained anything", async () => {
  const one = { ...sample.comparison.identities[0]!, identity: "ci:web-release", gained: [], lost: [],
    no_longer_approved: [{ permission: "app:payments-core#deploy", approved: false, weight: 3 }] };
  show(<SnapshotScreen />, { ...answers, [path(then!.label, now!.label)]: { ...sample.comparison, identities: [one] } });
  expect(await screen.findByText("still held, no longer approved")).toHaveClass("text-danger");
});

test("a single stored state explains how to get a second one", async () => {
  const asked = show(<SnapshotScreen />, { "GET /api/snapshots": [now] });
  expect(await screen.findByText(/seed --as-of/)).toBeInTheDocument();
  expect(asked.mock.calls.some(([url]) => url.includes("compare"))).toBe(false);
});

test("the oldest state cannot be compared with something earlier", async () => {
  show(<SnapshotScreen />, answers);
  await userEvent.selectOptions(await screen.findByLabelText("Later state"), then!.label);
  expect(screen.getByText(/No earlier state is stored/)).toBeInTheDocument();
  expect(screen.getByLabelText("Earlier state")).toBeDisabled();
});

test("equal states are called the same", async () => {
  const same = { ...sample.comparison, new_nodes: [], gone_nodes: [], changed_nodes: [], new_edges: [], gone_edges: [], changed_edges: [], identities: [] };
  show(<SnapshotScreen />, { ...answers, [path(then!.label, now!.label)]: same });
  expect(await screen.findByText("The two states are the same.")).toBeInTheDocument();
});
