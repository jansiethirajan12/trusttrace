"use client";

import { Problem } from "../basics";
import { day, identityPath, words } from "@/lib/format";
import type { Attack, Credential } from "@/lib/types";
import { useApi } from "@/lib/use-api";

const TRICKS: Record<string, string> = {
  "implied-access": "admin includes write, write includes read",
  "runtime-takeover": "whoever can change an application controls the account it runs as",
  "stored-secrets": "whoever administers an application can read the credentials stored in it",
  "instruct-agent": "a parent agent can give orders to its sub-agents",
  "service-disruption": "changing an application can stop the services that need it",
};

/** What the attacker is assumed to have and to be able to do. */
export function Assume({ id, attack, onChange }: { id: string; attack: Attack; onChange: (a: Attack) => void }) {
  const credentials = useApi<Credential[]>(identityPath(id, "/credentials"));
  const without = attack.without_rules ?? [];
  const send = (credential: string | undefined, off: string[]) =>
    onChange({ identity: id, ...(credential && { credential }), ...(off.length && { without_rules: off }) });
  return (
    <div className="mb-4 max-w-2xl space-y-3">
      <label className="block">
        <span className="text-muted mb-1 block text-xs">What does the attacker have?</span>
        <select className="field" value={attack.credential ?? ""} onChange={(e) => send(e.target.value, without)}>
          <option value="">Full control of the identity</option>
          {credentials.data?.map((c) => <option key={c.id} value={c.id}>Only a stolen credential: {c.id}{note(c)}</option>)}
        </select>
      </label>
      {credentials.error && <Problem>{credentials.error}</Problem>}
      <details>
        <summary className="text-muted cursor-pointer text-xs">What can the attacker do?{without.length > 0 && ` ${without.length} switched off`}</summary>
        <ul className="mt-2 space-y-1.5">
          {Object.entries(TRICKS).map(([rule, meaning]) => (
            <li key={rule}>
              <label className="flex items-baseline gap-2">
                <input type="checkbox" checked={!without.includes(rule)}
                  onChange={(e) => send(attack.credential, e.target.checked ? without.filter((r) => r !== rule) : [...without, rule])} />
                <span>{words(rule)}<span className="text-muted">: {meaning}</span></span>
              </label>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

function note(c: Credential): string {
  if (!c.still_works) return ", expired and no longer accepted";
  if (c.expires_at && c.last_used && c.expires_at < c.last_used) return `, expired on ${day(c.expires_at)} but still accepted`;
  return c.also_used_by.length ? `, also used by ${c.also_used_by.join(", ")}` : "";
}
