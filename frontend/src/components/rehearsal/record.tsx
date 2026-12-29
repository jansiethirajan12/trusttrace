"use client";

import Link from "next/link";
import { Problem, Section } from "../basics";
import { useAction } from "@/lib/use-api";

/** Records what the server works out itself. What is on this screen is never sent, so it cannot be edited on the way. */
export function Record({ id }: { id: string }) {
  const record = useAction<{ seq: number; hash: string }>();
  return (
    <Section title="Keep the proof">
      {record.data ? (
        <p role="status">Recorded as entry {record.data.seq}. <Link className="underline" href={`/evidence?entry=${record.data.seq}`}>Open it in the Evidence Room</Link></p>
      ) : (
        <>
          <p className="mb-3 max-w-2xl">The server repeats the whole investigation and adds its own result to the evidence ledger. Entries cannot be changed or removed afterwards.</p>
          <button type="button" className="button-quiet" disabled={record.busy} onClick={() => record.run("/findings", { identity: id })}>{record.busy ? "Recording…" : "Record this finding"}</button>
          {record.error && <Problem>{record.error}</Problem>}
        </>
      )}
    </Section>
  );
}
