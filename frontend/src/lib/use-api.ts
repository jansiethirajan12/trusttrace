"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, get, post } from "./api";

export interface Loaded<T> { data?: T; error?: string; loading: boolean; reload: () => void }

function toLogin() {
  const here = window.location.pathname + window.location.search;
  window.location.assign(`/login?next=${encodeURIComponent(here)}`);
}

/** Loads a path whenever it changes. Answers that arrive after the path has moved on are ignored. Pass null to wait. */
export function useApi<T>(path: string | null): Loaded<T> {
  const [round, setRound] = useState(0);
  const [answer, setAnswer] = useState<{ path: string; round: number; data?: T; error?: string }>();
  useEffect(() => {
    if (path === null) return;
    let current = true;
    get<T>(path).then(
      (data) => current && setAnswer({ path, round, data }),
      (error: ApiError) => {
        if (!current) return;
        if (error.status === 401) toLogin();
        else setAnswer({ path, round, error: error.message });
      },
    );
    return () => { current = false; };
  }, [path, round]);
  const reload = useCallback(() => setRound((r) => r + 1), []);
  const mine = answer?.path === path ? answer : undefined;
  return { data: mine?.data, error: mine?.error, loading: path !== null && mine?.round !== round, reload };
}

/** For buttons that ask the server to do something. */
export function useAction<T>() {
  const [state, setState] = useState<{ busy: boolean; data?: T; error?: string }>({ busy: false });
  const run = useCallback(async (path: string, body?: unknown): Promise<T | undefined> => {
    setState({ busy: true });
    try {
      const data = await post<T>(path, body);
      setState({ busy: false, data });
      return data;
    } catch (error) {
      if ((error as ApiError).status === 401) toLogin();
      setState({ busy: false, error: (error as Error).message });
    }
  }, []);
  return { ...state, run };
}
