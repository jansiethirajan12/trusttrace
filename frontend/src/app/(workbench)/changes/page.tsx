import type { Metadata } from "next";
import { ChangeScreen } from "@/components/changes/changes";

export const metadata: Metadata = { title: "Security Change Lab" };

export default function Page() {
  return <ChangeScreen />;
}
