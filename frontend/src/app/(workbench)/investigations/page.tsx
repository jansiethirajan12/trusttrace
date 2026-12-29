import type { Metadata } from "next";
import { Investigations } from "@/components/investigations";

export const metadata: Metadata = { title: "Investigations" };

export default function Page() {
  return <Investigations />;
}
