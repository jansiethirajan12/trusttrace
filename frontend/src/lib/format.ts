const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const MOMENT = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "medium", timeZone: "UTC" });

export const day = (iso: string) => DAY.format(new Date(iso));
export const moment = (iso: string) => `${MOMENT.format(new Date(iso))} UTC`;
export const percent = (share: number) => `${Math.round(share * 100)}%`;
/** "service_account" -> "service account" */
export const words = (code: string) => code.replaceAll(/[_-]/g, " ").replace(/\bai\b/, "AI");
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const identityPath = (id: string, part = "") => `/identities/${encodeURIComponent(id)}${part}`;
