import type { Metadata } from "next";
import { ResearchAssistant } from "@/components/assistant";

export const metadata: Metadata = { title: "Research Assistant" };

export default function Page() {
  return <ResearchAssistant />;
}
