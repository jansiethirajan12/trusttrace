import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { Evidence } from "@/components/evidence";
import { Wait } from "@/components/basics";
import type * as T from "@/lib/types";
import { useApi } from "@/lib/use-api";
import * as sample from "@/samples";
import { fakeApi, show } from "./fake-api";

/** Not run, only checked by TypeScript: every type must fit what the API really answers. */
export const contract: {
  overview: T.Overview; graph: T.TrustGraph; changes: T.GraphChanges; identities: T.IdentityRow[]; identity: T.Identity;
  authority: T.Authority; lineage: T.Lineage; behaviour: T.Use[]; drift: T.Drift; rehearsal: T.Rehearsal;
  containment: T.Containment; projects: T.ProjectRow[]; assessment: T.Assessment; findings: T.FindingRow[];
  finding: T.LedgerEntry; verify: T.Verification; issues: T.Issue[]; issue: T.IssueDetails; delegations: T.Delegation[]; instances: T.Instance[];
  records: T.RecordCheck[]; planned: T.TrustGraph;
} = sample;

test("a claim's evidence opens beside it and Escape closes it again", async () => {
  show(<Evidence ids={["dlg-01"]} />, { "GET /api/evidence/dlg-01": sample.evidence });
  const link = screen.getByRole("button", { name: "Open evidence dlg-01" });
  await userEvent.click(link);
  expect(await screen.findByText("ops-orchestrator")).toBeInTheDocument();
  await userEvent.keyboard("{Escape}");
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(link).toHaveFocus();
});

test("long evidence lists start short and can be opened", async () => {
  show(<Evidence ids={["a", "b", "c", "d", "e"]} />, {});
  expect(screen.queryByText("e")).toBeNull();
  await userEvent.click(screen.getByText("and 2 more"));
  expect(screen.getByText("e")).toBeInTheDocument();
});

function Name({ path }: { path: string }) {
  return <Wait on={useApi<{ name: string }>(path)}>{(d) => <p>{d.name}</p>}</Wait>;
}

test("a slow old answer never replaces a newer one", async () => {
  const waiting: Record<string, (r: Response) => void> = {};
  vi.stubGlobal("fetch", (url: string) => new Promise<Response>((resolve) => { waiting[url] = resolve; }));
  const { rerender } = render(<Name path="/old" />);
  rerender(<Name path="/new" />);
  waiting["/api/new"]!(Response.json({ name: "new" }));
  expect(await screen.findByText("new")).toBeInTheDocument();
  waiting["/api/old"]!(Response.json({ name: "old" }));
  await new Promise((r) => setTimeout(r, 20));
  expect(screen.getByText("new")).toBeInTheDocument();
});

test("problems are shown and can be retried", async () => {
  fakeApi({});
  render(<Name path="/thing" />);
  expect(await screen.findByRole("alert")).toHaveTextContent("nothing at");
  fakeApi({ "GET /api/thing": { name: "found it" } });
  await userEvent.click(screen.getByText("Try again"));
  await waitFor(() => expect(screen.getByText("found it")).toBeInTheDocument());
});
