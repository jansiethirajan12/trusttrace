import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";
import { AccountProvider } from "@/components/account";
import { EvidenceProvider } from "@/components/evidence";

export type Answers = Record<string, unknown>;

/** Answers requests from a list such as {"GET /api/overview": overview}. Anything not listed is a 404, like the real API. */
export function fakeApi(answers: Answers) {
  const asked = vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${decodeURIComponent(url)}`;
    const found = answers[key];
    if (found instanceof Response) return found.clone();
    return found === undefined ? Response.json({ detail: `nothing at ${key}` }, { status: 404 }) : Response.json(found);
  });
  vi.stubGlobal("fetch", asked);
  return asked;
}

export const sentBodies = (asked: ReturnType<typeof fakeApi>, path: string): unknown[] =>
  asked.mock.calls.filter(([url, init]) => url === path && init?.body).map(([, init]) => JSON.parse(String(init!.body)));

/** Draws a screen as someone with this role. */
export function show(screen: ReactNode, answers: Answers, role = "analyst") {
  const asked = fakeApi({ "GET /api/auth/me": { username: "sam", role, active: true }, ...answers });
  render(<AccountProvider><EvidenceProvider>{screen}</EvidenceProvider></AccountProvider>);
  return asked;
}
