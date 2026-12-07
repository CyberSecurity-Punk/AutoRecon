import { useCallback, useState } from "react"
import { dashboardClient } from "../services/client"
import type { AssessmentSummary, OverviewDays } from "../services/contracts"
import { useReadOnlyQuery } from "./useReadOnlyQuery"

export function useOverviewData(assessment: AssessmentSummary | undefined) {
  const [overviewVersion, setOverviewVersion] = useState(0)
  const [days, setDays] = useState<OverviewDays>(30)
  const loadOverview = useCallback((signal: AbortSignal) => {
    if (!assessment) throw new Error("Select an assessment first")
    return dashboardClient.overview(assessment, days, signal)
  }, [assessment, days])
  const overview = useReadOnlyQuery(loadOverview, Boolean(assessment), overviewVersion)
  return {
    overview, days, setDays,
    retryOverview: () => setOverviewVersion((version) => version + 1),
  }
}
