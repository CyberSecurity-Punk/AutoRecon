import { useCallback, useEffect, useState } from "react"
import { dashboardClient, DashboardApiError } from "../services/client"
import type { OverviewDays } from "../services/contracts"

type QueryState<T> =
  | { status: "idle" | "loading" }
  | { status: "ready"; data: T }
  | { status: "error"; message: string }

function useQuery<T>(load: (signal: AbortSignal) => Promise<T>, enabled: boolean, version: number): QueryState<T> {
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

export function useOverviewData(selectedId: string | null, enabled: boolean) {
  const [listVersion, setListVersion] = useState(0)
  const [overviewVersion, setOverviewVersion] = useState(0)
  const [days, setDays] = useState<OverviewDays>(30)
  const list = useQuery(dashboardClient.assessments, enabled, listVersion)
  const assessment = list.status === "ready" ? list.data.find((item) => item.assessment_id === selectedId) : undefined
  const loadOverview = useCallback((signal: AbortSignal) => {
    if (!assessment) throw new Error("Select an assessment first")
    return dashboardClient.overview(assessment, days, signal)
  }, [assessment, days])
  const overview = useQuery(loadOverview, Boolean(assessment), overviewVersion)
  return {
    list, assessment, overview, days, setDays,
    refresh: () => setListVersion((version) => version + 1),
    retryOverview: () => setOverviewVersion((version) => version + 1),
  }
}
