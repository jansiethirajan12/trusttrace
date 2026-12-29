import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { ChangeScreen } from "@/components/changes/changes";
import * as sample from "@/samples";
import { sentBodies, show } from "./fake-api";
import { address } from "./fake-navigation";

vi.mock("next/navigation", async () => (await import("./fake-navigation")).navigation);

const PATH = "/api/simulations/projects-together";
const answers = { "GET /api/projects": sample.projects, "GET /api/graph": sample.graph, [`POST ${PATH}`]: sample.together };
beforeEach(() => address.set("/changes?project=together"));

test("only the ticked projects are sent, and the dangerous pair is named", async () => {
  const asked = show(<ChangeScreen />, answers);
  const wanted = new Set(sample.together.projects.map((p) => p.id));
  const boxes = await screen.findAllByRole("checkbox");
  expect(boxes).toHaveLength(sample.projects.length);
  for (const p of sample.projects) if (!wanted.has(p.id)) await userEvent.click(screen.getByRole("checkbox", { name: new RegExp(p.name) }));
  await userEvent.click(screen.getByRole("button", { name: "Assess them together" }));
  expect(await screen.findByText("could newly reach")).toBeInTheDocument();
  const sent = sentBodies(asked, PATH) as { projects: string[] }[];
  expect(new Set(sent[0]!.projects)).toEqual(wanted);
  const names = sample.together.only_together[0]!.needs.map((id) => sample.together.projects.find((p) => p.id === id)!.name);
  for (const name of names) expect(screen.getByText(/^It takes/)).toHaveTextContent(name);
});

test("one project alone cannot be assessed together", async () => {
  show(<ChangeScreen />, answers);
  for (const box of (await screen.findAllByRole("checkbox")).slice(1)) await userEvent.click(box);
  expect(screen.getByRole("button", { name: "Assess them together" })).toBeDisabled();
  expect(screen.getByText("Choose at least two.")).toBeInTheDocument();
});

test("nothing special is said when nothing special happens", async () => {
  show(<ChangeScreen />, { ...answers, [`POST ${PATH}`]: { ...sample.together, only_together: [] } });
  await userEvent.click(await screen.findByRole("button", { name: "Assess them together" }));
  expect(await screen.findByText(/^Nothing\. Together/)).toBeInTheDocument();
  expect(screen.queryByText("could newly reach")).toBeNull();
});
