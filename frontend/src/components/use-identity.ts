"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback } from "react";

/** The identity under investigation lives in the address, so a screen can be bookmarked and the back button works. */
export function useIdentity(): [string | null, (id: string | null) => void] {
  const router = useRouter();
  const path = usePathname();
  const id = useSearchParams().get("identity");
  const choose = useCallback((next: string | null) =>
    router.push(next ? `${path}?identity=${encodeURIComponent(next)}` : path, { scroll: false }), [router, path]);
  return [id, choose];
}
