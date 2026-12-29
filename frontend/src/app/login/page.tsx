import type { Metadata } from "next";
import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "Log in" };

export default function LoginPage() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center px-6">
      <h1 className="text-2xl font-semibold">TrustTrace</h1>
      <p className="text-muted mt-2 mb-8">Find out who can really do what, how they came to be able to, and the smallest safe way to fix it.</p>
      <LoginForm />
      <p className="text-muted mt-8 text-xs">Every company, person and log entry in here is fictional.</p>
    </main>
  );
}
