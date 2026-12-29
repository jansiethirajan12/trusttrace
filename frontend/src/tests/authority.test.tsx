import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { AuthorityScreen } from "@/components/authority";
import * as sample from "@/samples";
import { show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const AGENT = "agent:ledger-sweeper";
const PATH = `GET /api/identities/${AGENT}`;
const answers = {
  "GET /api/identities": sample.identities, [PATH]: sample.identity, [`${PATH}/authority`]: sample.authority,
  [`${PATH}/lineage?resource=app:payments-core&action=admin`]: sample.lineage,
};
beforeEach(() => address.reset());

test("choosing an identity puts it in the address and tells its story", async () => {
  show(<AuthorityScreen />, answers);
  await userEvent.type(await screen.findByRole("searchbox"), "sweeper");
  await userEvent.click(within(screen.getByRole("complementary")).getByRole("button"));
  expect(address.get()).toBe("/?identity=agent%3Aledger-sweeper");
  expect(await screen.findByText("100%")).toBeInTheDocument();
  expect(screen.getByText("nobody is accountable")).toBeInTheDocument();
});

test("the most serious permission is traced at once, back to a person and to where approval ends", async () => {
  address.set(`/?identity=${AGENT}`);
  show(<AuthorityScreen />, answers);
  expect(await screen.findByText("approval ends here")).toBeInTheDocument();
  const chain = screen.getByText("accountable person").closest("ol")!;
  const names = within(chain).getAllByRole("listitem").map((li) => li.textContent);
  expect(names[0]).toContain(sample.lineage.accountable_human);
  expect(names.at(-1)).toContain(AGENT);
  expect(names.filter((n) => n)).toHaveLength(sample.lineage.chain.length + 1);
});

test("an unknown identity in the address is explained, not hidden", async () => {
  address.set("/?identity=agent:nobody");
  show(<AuthorityScreen />, { ...answers, "GET /api/identities/agent:nobody": Response.json({ detail: "no identity called agent:nobody" }, { status: 404 }) });
  expect(await screen.findByRole("alert")).toHaveTextContent("no identity called agent:nobody");
});
