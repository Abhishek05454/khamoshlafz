"use client";

import { useEffect, useState } from "react";
import { ApiError } from "@/lib/api";

export type RemoteState<T> =
  | { status: "loading"; data: null; error: null }
  | { status: "success"; data: T; error: null }
  | { status: "error"; data: null; error: ApiError | Error };

export function useApiData<T>(load: () => Promise<T>, dependencies: readonly unknown[]) {
  const requestKey = JSON.stringify(dependencies);
  const [result, setResult] = useState<{ key: string; state: RemoteState<T> } | null>(null);

  useEffect(() => {
    let active = true;
    load().then(
      (data) => {
        if (active) setResult({ key: requestKey, state: { status: "success", data, error: null } });
      },
      (error: unknown) => {
        if (active) {
          setResult({
            key: requestKey,
            state: {
              status: "error",
              data: null,
              error: error instanceof Error ? error : new Error("An unexpected error occurred."),
            },
          });
        }
      },
    );
    return () => {
      active = false;
    };
    // The dependency list is supplied by each page as stable scalar values.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey]);

  return result?.key === requestKey
    ? result.state
    : { status: "loading", data: null, error: null } as RemoteState<T>;
}
