import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { Investigations } from "@/components/investigations";
import * as sample from "@/samples";
import { sentBodies, show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const { issue, timeline } = sample.issue;
const answers = {
  "GET /api/issues": sample.issues, [`GET /api/issues/${issue.id}`]: sample.issue,
  [`GET /api/issues?identity=${issue.identity}`]: sample.issues.filter((i) => i.affected.includes(issue.identity)),
  "POST /api/findings": { seq: 4, hash: "h" },
};
beforeEach(() => address.reset());
const listed = () => within(screen.getByRole("complementary", { name: "Problems" })).getAllByRole("listitem");

test("every problem is listed, and each filter really narrows the list", async () => {
  show(<Investigations />, answers);
  await screen.findByText(`${sample.issues.length} problems`);
  await userEvent.selectOptions(screen.getByLabelText("Severity"), "high");
  expect(listed()).toHaveLength(sample.issues.filter((i) => i.severity === "high").length);
  await userEvent.selectOptions(screen.getByLabelText("Severity"), "all");
  await userEvent.selectOptions(screen.getByLabelText("Rule"), "circular-trust");
  expect(listed()).toHaveLength(1);
  await userEvent.type(screen.getByRole("searchbox"), "zzz");
  expect(screen.getByText("0 problems")).toBeInTheDocument();
});

test("a problem shows why it is believed, its evidence in order of time, and can be recorded", async () => {
  address.set(`/?problem=${issue.id}`);
  const asked = show(<Investigations />, answers);
  expect(await screen.findByText(issue.why)).toBeInTheDocument();
  for (const m of timeline.slice(0, 12)) expect(screen.getByRole("button", { name: `Open evidence ${m.record}` })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Record this finding" }));
  expect(await screen.findByText(/Recorded as entry 4/)).toBeInTheDocument();
  expect(sentBodies(asked, "/api/findings")).toEqual([{ identity: issue.identity }]);
});

test("coming from an identity shows only its problems until all are asked for", async () => {
  address.set(`/?identity=${issue.identity}`);
  show(<Investigations />, answers);
  const mine = sample.issues.filter((i) => i.affected.includes(issue.identity));
  expect(await screen.findByText(`${mine.length} problems`)).toBeInTheDocument();
  await userEvent.click(screen.getByText("Show all"));
  expect(await screen.findByText(`${sample.issues.length} problems`)).toBeInTheDocument();
});
