import { fireEvent, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { DebtScreen } from "@/components/debt";
import * as sample from "@/samples";
import { show } from "./fake-api";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

test("the sum, its history, what to solve first and what was solved are shown", async () => {
  show(<DebtScreen />, { "GET /api/debt": sample.debt });
  expect(await screen.findByText(String(sample.debt.total), { selector: "div" })).toBeInTheDocument();
  expect(screen.getByRole("img", { name: new RegExp(`Weekly trust debt .* ending at ${sample.debt.total}`) })).toBeInTheDocument();
  expect(screen.getByText("Harmless one by one, serious together")).toBeInTheDocument();
  expect(screen.getByText(/^13 Aug 2026 to 17 Sept? 2026$/)).toBeInTheDocument();
  fireEvent.click(screen.getByText("Show as a table"));
  expect(screen.getAllByText(/, projected$/)).toHaveLength(sample.debt.if_ignored.length);
});

test("a company without problems says so", async () => {
  const clean = { total: 0, unit: "points, not money", by_kind: {}, history: [], if_ignored: [], identities: [], solved: [], combinations: [], fix_first: [] };
  show(<DebtScreen />, { "GET /api/debt": clean });
  expect(await screen.findByText("There is no open problem.")).toBeInTheDocument();
  expect(screen.getByText("No problem on record has been solved yet.")).toBeInTheDocument();
});
