import type { Metadata } from "next";
import { SnapshotScreen } from "@/components/snapshots";

export const metadata: Metadata = { title: "Snapshot Comparison" };

export default function Page() {
  return <SnapshotScreen />;
}
