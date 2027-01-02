import type { Metadata } from "next";
import { RiskScreen } from "@/components/risk/risks";

export const metadata: Metadata = { title: "Technology Risk" };

export default function Page() {
  return <RiskScreen />;
}
