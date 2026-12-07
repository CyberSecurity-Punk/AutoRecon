import { useEffect, useState } from "react"
import { DashboardApiError } from "../services/client"

export type QueryState<T> =
  | { status: "idle" | "loading" }
  | { status: "ready"; data: T }
  | { status: "error"; message: string }

export function useReadOnlyQuery<T>(load: (signal: AbortSignal) => Promise<T>, enabled: boolean, version: number): QueryState<T> {
  const [result, setResult] = useState<{ load: typeof load; version: number; state: QueryState<T> }>()
  useEffect(() => {
    if (!enabled) return
    const controller = new AbortController()
    const update = (state: QueryState<T>) => {
      if (!controller.signal.aborted) setResult({ load, version, state })
    }
    void load(controller.signal).then(
      (data) => update({ status: "ready", data }),
      (error: unknown) => update({ status: "error", message: error instanceof DashboardApiError ? error.message : "Could not load local assessment data." }),
    )
    return () => controller.abort()
  }, [enabled, load, version])
  if (!enabled) return { status: "idle" }
  return result?.load === load && result.version === version ? result.state : { status: "loading" }
}
