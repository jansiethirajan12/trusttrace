/** How screens talk to the API, always through this website's own server. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

/** The API explains problems either as a sentence or as a list with one entry per wrong field. */
function explain(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail))
    return detail.map((d: { loc: (string | number)[]; msg: string }) => `${d.loc.slice(1).join(" › ")}: ${d.msg}`).join("; ");
  return "Something went wrong.";
}

export async function request<T>(url: string, method = "GET", body?: unknown): Promise<T> {
  let answer: Response;
  try {
    answer = await fetch(url, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "The TrustTrace website cannot be reached.");
  }
  if (answer.status === 204) return undefined as T;
  const content = await answer.json().catch(() => null);
  if (!answer.ok) throw new ApiError(answer.status, explain(content?.detail));
  return content as T;
}

export const get = <T>(path: string) => request<T>(`/api${path}`);
export const post = <T>(path: string, body?: unknown) => request<T>(`/api${path}`, "POST", body);

/** Saves a file from the API. A failed request is reported like any other, instead of being saved as if it were the file. */
export async function download(path: string, name: string): Promise<void> {
  const answer = await fetch(`/api${path}`).catch(() => { throw new ApiError(0, "The TrustTrace website cannot be reached."); });
  if (!answer.ok) throw new ApiError(answer.status, explain((await answer.json().catch(() => null))?.detail));
  const url = URL.createObjectURL(await answer.blob());
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  URL.revokeObjectURL(url);
}

/** Only ever go to a page of this website after logging in, whatever the address bar says. */
export function safeNext(next: string | null): string {
  if (!next?.startsWith("/")) return "/";
  const url = new URL(next, "http://here.invalid");
  return url.origin === "http://here.invalid" ? url.pathname + url.search : "/";
}
