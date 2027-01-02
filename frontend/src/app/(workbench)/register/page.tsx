import type { Metadata } from "next";
import { RegisterScreen } from "@/components/register/register";

export const metadata: Metadata = { title: "Enterprise Register" };

export default function Page() {
  return <RegisterScreen />;
}
