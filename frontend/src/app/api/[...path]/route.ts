import { cookies } from "next/headers";
import { callApi, isFromThisSite, problem, SESSION_COOKIE } from "@/lib/server-api";

/** Passes a request on to the API and adds the login token on the way. */
async function forward(request: Request): Promise<Response> {
  const { pathname, search } = new URL(request.url);
  const path = pathname.slice("/api".length);
  // Logging in this way would hand the token to page scripts. /session is the only way in.
  let plain: string;
  try {
    plain = decodeURIComponent(path);
  } catch {
    return problem(400, "This address is not valid.");
  }
  if (plain.startsWith("/auth/login")) return problem(404, "Use /session to log in.");
  if (request.method !== "GET" && !isFromThisSite(request)) return problem(403, "This request came from another website.");
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) return problem(401, "Log in first.");
  const answer = await callApi(path + search, {
    method: request.method,
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: request.method === "GET" ? undefined : await request.text(),
  });
  return new Response(answer.body, {
    status: answer.status,
    headers: { "Content-Type": answer.headers.get("Content-Type") ?? "application/json", "Cache-Control": "no-store" },
  });
}

export { forward as GET, forward as POST };
