"use client";

import { useState, type FormEvent } from "react";
import { request, safeNext } from "@/lib/api";

export function LoginForm() {
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setProblem("");
    try {
      await request("/session", "POST", { username: form.get("username"), password: form.get("password") });
      window.location.assign(safeNext(new URLSearchParams(window.location.search).get("next")));
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }

  // method="post" keeps the password out of the address bar if the page's script has not loaded yet
  return (
    <form onSubmit={submit} method="post" className="space-y-4">
      <div>
        <label htmlFor="username" className="label">Username</label>
        <input id="username" name="username" className="field" autoComplete="username" autoFocus required />
      </div>
      <div>
        <label htmlFor="password" className="label">Password</label>
        <input id="password" name="password" type="password" className="field" autoComplete="current-password" required />
      </div>
      {problem && <p role="alert" className="text-danger">{problem}</p>}
      <button className="button w-full" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
    </form>
  );
}
