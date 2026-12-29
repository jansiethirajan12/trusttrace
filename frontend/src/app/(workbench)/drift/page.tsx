import type { Metadata } from "next";
import { DriftScreen } from "@/components/drift/drift";

export const metadata: Metadata = { title: "Trust Drift" };

export default function Page() {
  return <DriftScreen />;
}
