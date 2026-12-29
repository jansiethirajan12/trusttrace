import { useSyncExternalStore } from "react";

/** A small stand-in for the browser's address bar. */
let url = new URL("http://test/");
const listeners = new Set<() => void>();
const go = (to: string) => { url = new URL(to, url); listeners.forEach((l) => l()); };
const useUrl = () => useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => url);
const router = { push: go, replace: go };

export const address = { set: go, reset: () => go("/"), get: () => url.pathname + url.search };
export const navigation = {
  usePathname: () => useUrl().pathname,
  useSearchParams: () => useUrl().searchParams,
  useRouter: () => router,
};
