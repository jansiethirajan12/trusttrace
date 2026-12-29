"use client";

import { createContext, useContext, type ReactNode } from "react";
import type { Account } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const Me = createContext<Account | undefined>(undefined);
export const useAccount = () => useContext(Me);

export function AccountProvider({ children }: { children: ReactNode }) {
  return <Me value={useApi<Account>("/auth/me").data}>{children}</Me>;
}

/** Viewers may read everything but start nothing. The API enforces this; here we only avoid offering what will be refused. */
export function useMayAct(): boolean {
  const role = useAccount()?.role;
  return role === "analyst" || role === "admin";
}

export function ViewerNote() {
  const account = useAccount();
  return account?.role === "viewer" ? <p className="text-muted text-xs">Your role can read results but not start this.</p> : null;
}
