import { cookies } from "next/headers";
import { callApi, isFromThisSite, problem, SESSION_COOKIE } from "@/lib/server-api";

/** Log in: swap the password for a token, and keep the token in a cookie that page scripts cannot read. */
export async function POST(request: Request): Promise<Response> {
  if (!isFromThisSite(request)) return problem(403, "This request came from another website.");
  const answer = await callApi("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
  if (!answer.ok) return new Response(answer.body, { status: answer.status, headers: { "Content-Type": "application/json" } });
  const token: { access_token: string; expires_in_minutes: number } = await answer.json();
  (await cookies()).set(SESSION_COOKIE, token.access_token, {
    httpOnly: true,
    sameSite: "strict",
    secure: new URL(request.url).protocol === "https:",
    path: "/",
    maxAge: token.expires_in_minutes * 60,
  });
  return new Response(null, { status: 204 });
}

/** Log out: here, and everywhere else the same account is logged in. */
export async function DELETE(request: Request): Promise<Response> {
  if (!isFromThisSite(request)) return problem(403, "This request came from another website.");
  const jar = await cookies();
  const token = jar.get(SESSION_COOKIE)?.value;
  jar.delete(SESSION_COOKIE);
  // Also end it on the API, so that a copied token is worthless. Without an answer the cookie is gone all the same.
  if (token) await callApi("/auth/logout", { method: "POST", headers: { Authorization: `Bearer ${token}` } });
  return new Response(null, { status: 204 });
}
