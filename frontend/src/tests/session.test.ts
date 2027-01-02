// @vitest-environment node
import { beforeEach, expect, test, vi } from "vitest";
import { safeNext } from "@/lib/api";

const jar = { set: vi.fn(), get: vi.fn(), delete: vi.fn() };
vi.mock("next/headers", () => ({ cookies: async () => jar }));

const { GET, POST } = await import("@/app/api/[...path]/route");
const session = await import("@/app/session/route");
const backend = vi.fn();
const HERE = "http://127.0.0.1:3000";

function sent(path: string, method = "POST", origin: string | null = HERE, body = "{}"): Request {
  const headers = new Headers({ host: "127.0.0.1:3000" });
  if (origin) headers.set("origin", origin);
  return new Request(HERE + path, { method, headers, body: method === "GET" ? undefined : body });
}

beforeEach(() => {
  vi.clearAllMocks();
  jar.get.mockReturnValue({ value: "the-token" });
  backend.mockImplementation(async () => Response.json({ access_token: "the-token", expires_in_minutes: 60 }));
  vi.stubGlobal("fetch", backend);
});

test("logging in stores the token where page scripts cannot read it, and never sends it to them", async () => {
  const answer = await session.POST(sent("/session"));
  expect(answer.status).toBe(204);
  expect(await answer.text()).toBe("");
  expect(jar.set.mock.calls[0]![2]).toMatchObject({ httpOnly: true, sameSite: "strict", maxAge: 3600 });
});

test("a wrong password sets no cookie", async () => {
  backend.mockResolvedValue(Response.json({ detail: "wrong username or password" }, { status: 401 }));
  expect((await session.POST(sent("/session"))).status).toBe(401);
  expect(jar.set).not.toHaveBeenCalled();
});

test.each([["another site", "http://evil.test"], ["no origin", null], ["a broken origin", "null"]])(
  "requests from %s are refused before they reach the API",
  async (_, origin) => {
    for (const answer of [
      await session.POST(sent("/session", "POST", origin)),
      await session.DELETE(sent("/session", "DELETE", origin)),
      await POST(sent("/api/findings", "POST", origin)),
    ])
      expect(answer.status).toBe(403);
    expect(backend).not.toHaveBeenCalled();
  },
);

test("requests are passed on with the token and the question intact", async () => {
  await GET(sent("/api/graph?at=2026-08-01T00%3A00%3A00Z", "GET"));
  const [url, init] = backend.mock.calls[0]!;
  expect(url).toBe("http://127.0.0.1:8000/graph?at=2026-08-01T00%3A00%3A00Z");
  expect(init.headers.Authorization).toBe("Bearer the-token");
});

test("without a session nothing is passed on", async () => {
  jar.get.mockReturnValue(undefined);
  expect((await GET(sent("/api/graph", "GET"))).status).toBe(401);
  expect(backend).not.toHaveBeenCalled();
});

test.each(["/api/auth/login", "/api/%61uth/login", "/api/x/../auth/login"])("%s cannot be used to read the token", async (path) => {
  expect((await POST(sent(path))).status).toBe(404);
  expect(backend).not.toHaveBeenCalled();
});

test("P1-020: an address that cannot be decoded is refused instead of crashing the website", async () => {
  expect((await GET(sent("/api/identities/%E0%A4%A", "GET"))).status).toBe(400);
  expect(backend).not.toHaveBeenCalled();
});

test("an API that is switched off is explained", async () => {
  backend.mockRejectedValue(new TypeError("fetch failed"));
  const answer = await GET(sent("/api/graph", "GET"));
  expect(answer.status).toBe(502);
  expect((await answer.json()).detail).toContain("cannot be reached");
});

test.each([
  ["/drift?identity=agent:x", "/drift?identity=agent:x"], [null, "/"], ["//evil.test", "/"], ["/\\evil.test", "/"],
  ["https://evil.test", "/"], ["javascript:alert(1)", "/"]])("after login %s leads to %s", (next, expected) => {
  expect(safeNext(next)).toBe(expected);
});

test("logging out also ends the login on the API, and works even if the API is down", async () => {
  backend.mockResolvedValue(new Response(null, { status: 204 }));
  expect((await session.DELETE(sent("/session", "DELETE"))).status).toBe(204);
  const [url, init] = backend.mock.calls[0]!;
  expect(url).toBe("http://127.0.0.1:8000/auth/logout");
  expect(init.headers.Authorization).toBe("Bearer the-token");
  backend.mockRejectedValue(new Error("down"));
  expect((await session.DELETE(sent("/session", "DELETE"))).status).toBe(204);
  expect(jar.delete).toHaveBeenCalledTimes(2);
});
