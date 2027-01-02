"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import type { ReactNode } from "react";
import { AccountProvider, useAccount } from "./account";
import { EvidenceProvider } from "./evidence";
import { request } from "@/lib/api";
import { day } from "@/lib/format";
import { SCREENS } from "@/lib/screens";
import type { Overview } from "@/lib/types";
import { useApi } from "@/lib/use-api";

/** Everything around a screen: the menu, whose company this is, and who is logged in. */
export function Shell({ children }: { children: ReactNode }) {
  return (
    <AccountProvider>
      <EvidenceProvider>
        <div className="flex h-dvh flex-col md:flex-row">
          <Menu />
          <main className="min-h-0 min-w-0 flex-1 overflow-y-auto">{children}</main>
        </div>
      </EvidenceProvider>
    </AccountProvider>
  );
}

function Menu() {
  const here = usePathname();
  const identity = useSearchParams().get("identity");
  const company = useApi<Overview>("/overview");
  const account = useAccount();
  // The identity under investigation stays selected from screen to screen
  const query = identity ? `?identity=${encodeURIComponent(identity)}` : "";

  async function logOut() {
    await request("/session", "DELETE").catch(() => {});
    window.location.assign("/login");
  }

  return (
    <nav aria-label="Screens" className="bg-panel border-line flex shrink-0 gap-1 overflow-x-auto border-b p-3 md:w-52 md:flex-col md:border-r md:border-b-0 md:p-4">
      <div className="mr-4 md:mr-0 md:mb-4">
        <p className="font-semibold">TrustTrace</p>
        <p className="text-muted hidden text-xs md:block">
          {["/register", "/access", "/risk", "/controls"].includes(here) ? "Halden Bank (fictional)" : company.data ? `Halden Freight (fictional), as of ${day(company.data.as_of)}` : company.error}
        </p>
      </div>
      {SCREENS.map((s, i) => (
        <div key={s.path} className="shrink-0">
          {s.step !== SCREENS[i - 1]?.step && <p className="text-muted hidden px-2 pt-3 pb-1 text-xs md:block">{s.step}</p>}
          <Link href={s.path + query} aria-current={here === s.path ? "page" : undefined}
            className="hover:bg-raised aria-[current]:bg-raised text-muted aria-[current]:text-text block rounded px-2 py-1.5 whitespace-nowrap aria-[current]:font-medium">
            {s.name}
          </Link>
        </div>
      ))}
      <div className="ml-auto flex shrink-0 items-center gap-3 text-xs md:mt-auto md:ml-0 md:justify-between">
        {account && <span className="text-muted">{account.username}, {account.role}</span>}
        <button type="button" className="hover:underline" onClick={logOut}>Log out</button>
      </div>
    </nav>
  );
}
