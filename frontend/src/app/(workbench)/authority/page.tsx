import type { Metadata } from "next";
import { AuthorityScreen } from "@/components/authority";

export const metadata: Metadata = { title: "Authority DNA" };

export default function Page() {
  return <AuthorityScreen />;
}
