import type { Metadata } from "next";
import { RehearsalScreen } from "@/components/rehearsal/rehearsal";

export const metadata: Metadata = { title: "Breach Rehearsal" };

export default function Page() {
  return <RehearsalScreen />;
}
