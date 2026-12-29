import type { Metadata } from "next";
import { DebtScreen } from "@/components/debt";

export const metadata: Metadata = { title: "Trust Debt" };

export default function Page() {
  return <DebtScreen />;
}
