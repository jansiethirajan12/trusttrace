import type { Metadata } from "next";
import { ControlScreen } from "@/components/controls/controls";

export const metadata: Metadata = { title: "Control Assurance" };

export default function Page() {
  return <ControlScreen />;
}
