import { decodeAssessmentPage, decodeOverview, isAssessmentId } from "./contracts"
import type { AssessmentSummary, OverviewDays } from "./contracts"

const defaultBase = "http://127.0.0.1:8765"
const messages = {
  configuration: "Set the dashboard API address to a 127.0.0.1 HTTP endpoint with an explicit port.",
  network: "Could not reach the local dashboard backend. Check that it is running and allows this frontend origin.",
  http: "The local backend could not complete the request. Check that its assessment database is available.",
  invalid: "The local backend returned an unexpected response.",
  timeout: "The local backend took too long to respond. Try again.",
}

export class DashboardApiError extends Error {
  constructor(readonly kind: keyof typeof messages) {
    super(messages[kind])
    this.name = "DashboardApiError"
  }
}

export function createDashboardClient(base = import.meta.env.VITE_API_BASE_URL ?? defaultBase, timeoutMs = 8000) {
  async function get<T>(path: string, decode: (data: unknown) => T, signal: AbortSignal): Promise<T> {
    const port = /^http:\/\/127\.0\.0\.1:([1-9]\d{0,4})\/?$/.exec(base)?.[1]
    if (!port || Number(port) > 65535) throw new DashboardApiError("configuration")

    const controller = new AbortController()
    const cancel = () => controller.abort()
    let timedOut = false
    const timer = setTimeout(() => {
      timedOut = true
      controller.abort()
    }, timeoutMs)
    signal.addEventListener("abort", cancel, { once: true })
    if (signal.aborted) cancel()
    const checkCancellation = () => {
      if (timedOut) throw new DashboardApiError("timeout")
      signal.throwIfAborted()
    }
    try {
      checkCancellation()
      const response = await fetch(`http://127.0.0.1:${port}${path}`, {
        method: "GET", credentials: "omit", redirect: "error", cache: "no-store",
        referrerPolicy: "no-referrer", signal: controller.signal,
      })
      checkCancellation()
      if (!response.ok) throw new DashboardApiError("http")
      try {
        const body: unknown = await response.json()
        checkCancellation()
        return decode(body)
      } catch {
        checkCancellation()
        throw new DashboardApiError("invalid")
      }
    } catch (error) {
      checkCancellation()
      if (error instanceof DashboardApiError) throw error
      throw new DashboardApiError("network")
    } finally {
      clearTimeout(timer)
      signal.removeEventListener("abort", cancel)
    }
  }

  return {
    async assessments(signal: AbortSignal) {
      const pageSize = 100
      const assessments = new Map<string, AssessmentSummary>()
      for (let page = 1; page <= 10_000; page++) {
        const result = await get(`/api/assessments?page=${page}&page_size=${pageSize}`, decodeAssessmentPage, signal)
        if (result.page !== page || result.page_size !== pageSize || result.items.length > pageSize) throw new DashboardApiError("invalid")
        for (const item of result.items) assessments.set(item.assessment_id, item)
        if (page * pageSize >= result.total) return [...assessments.values()]
      }
      throw new DashboardApiError("invalid")
    },
    async overview(assessment: AssessmentSummary, days: OverviewDays, signal: AbortSignal) {
      const id = assessment.assessment_id
      if (!isAssessmentId(id)) throw new DashboardApiError("invalid")
      const result = await get(`/api/assessments/${id}/overview?days=${days}`, decodeOverview, signal)
      const sameContext = (value: Pick<AssessmentSummary, "assessment_id" | "scope_id" | "revision">) =>
        value.assessment_id === id && value.scope_id === assessment.scope_id && value.revision === assessment.revision
      if (!sameContext(result) || !sameContext(result.assessment) || result.scope.pinned.revision !== assessment.revision) {
        throw new DashboardApiError("invalid")
      }
      return result
    },
  }
}

export const dashboardClient = createDashboardClient()
