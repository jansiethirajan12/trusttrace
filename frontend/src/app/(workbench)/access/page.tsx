import type { Metadata } from "next";
import { AccessScreen } from "@/components/access/access";

export const metadata: Metadata = { title: "Access Governance" };

export default function Page() {
  return <AccessScreen />;
}
