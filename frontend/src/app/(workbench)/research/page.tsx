import type { Metadata } from "next";
import { ResearchLab } from "@/components/research";

export const metadata: Metadata = { title: "Research Lab" };

export default function Page() {
  return <ResearchLab />;
}
