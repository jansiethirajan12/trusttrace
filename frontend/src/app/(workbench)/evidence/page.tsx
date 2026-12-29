import type { Metadata } from "next";
import { EvidenceRoom } from "@/components/evidence-room";

export const metadata: Metadata = { title: "Evidence Room" };

export default function Page() {
  return <EvidenceRoom />;
}
