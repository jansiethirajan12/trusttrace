/** Runs on the website's server only. The browser never talks to the API directly and never sees the login token. */

export const SESSION_COOKIE = "trusttrace_session";
const API_URL = process.env.TRUSTTRACE_API_URL ?? "http://127.0.0.1:8000";

export function problem(status: number, detail: string): Response {
  return Response.json({ detail }, { status });
}

/** Another website could make a visitor's browser send requests here. Browsers always name the sending site in Origin. */
export function isFromThisSite(request: Request): boolean {
  const origin = request.headers.get("origin");
  return origin !== null && URL.canParse(origin) && new URL(origin).host === request.headers.get("host");
}

/** A model on your own computer may need two or three minutes for an answer. Everything else is quick. */
const patience = (path: string) => (path === "/assistant/answers" ? 200_000 : 30_000);

export async function callApi(path: string, init: RequestInit = {}): Promise<Response> {
  try {
    return await fetch(API_URL + path, { ...init, cache: "no-store", redirect: "manual", signal: AbortSignal.timeout(patience(path)) });
  } catch (error) {
    if ((error as Error).name === "TimeoutError") return problem(504, "The TrustTrace API took too long to answer.");
    return problem(502, "The TrustTrace API cannot be reached. Is it running?");
  }
}
