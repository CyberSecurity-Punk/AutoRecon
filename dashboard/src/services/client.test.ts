import { describe, expect, it, vi } from "vitest"
import { assessmentPage, firstAssessment, overviewFixture, secondAssessment } from "../test/apiFixtures"
import { createDashboardClient } from "./client"

const base = "http://127.0.0.1:8765"
const signal = () => new AbortController().signal

describe("local dashboard API client", () => {
  it("loads assessment pages using GET without credentials or redirects", async () => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(Response.json({ ...assessmentPage([firstAssessment]), total: 101 }))
      .mockResolvedValueOnce(Response.json({ ...assessmentPage([secondAssessment]), page: 2, total: 101 }))
    vi.stubGlobal("fetch", fetch)
    await expect(createDashboardClient(base).assessments(signal())).resolves.toEqual([firstAssessment, secondAssessment])
    expect(fetch).toHaveBeenNthCalledWith(1, `${base}/api/assessments?page=1&page_size=100`, expect.objectContaining({ method: "GET", credentials: "omit", redirect: "error" }))
    expect(fetch).toHaveBeenNthCalledWith(2, `${base}/api/assessments?page=2&page_size=100`, expect.anything())
  })

  it("loads a typed overview for the selected immutable context", async () => {
    const fetch = vi.fn().mockResolvedValue(Response.json(overviewFixture()))
    vi.stubGlobal("fetch", fetch)
    await expect(createDashboardClient(base).overview(firstAssessment, 7, signal())).resolves.toEqual(overviewFixture())
    expect(fetch).toHaveBeenCalledWith(`${base}/api/assessments/${firstAssessment.assessment_id}/overview?days=7`, expect.anything())
  })

  it("redacts internal details from network and HTTP errors", async () => {
    const secret = "C:/private/assessments.sqlite"
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new Error(secret))
      .mockResolvedValueOnce(Response.json({ detail: secret }, { status: 503 })))
    const api = createDashboardClient(base)
    await expect(api.assessments(signal())).rejects.toMatchObject({ kind: "network", message: expect.not.stringContaining(secret) })
    await expect(api.assessments(signal())).rejects.toMatchObject({ kind: "http", message: expect.not.stringContaining(secret) })
  })

  it("rejects malformed data, an unexpected assessment and a mismatched pinned revision", async () => {
    const wronglyPinned = overviewFixture()
    wronglyPinned.scope.pinned.revision = 8
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(new Response("not JSON"))
      .mockResolvedValueOnce(Response.json({ ...assessmentPage(), items: [{ revision: 2 }] }))
      .mockResolvedValueOnce(Response.json(overviewFixture(secondAssessment)))
      .mockResolvedValueOnce(Response.json(wronglyPinned)))
    const api = createDashboardClient(base)
    for (let attempt = 0; attempt < 2; attempt++) {
      await expect(api.assessments(signal())).rejects.toMatchObject({ kind: "invalid" })
    }
    for (let attempt = 0; attempt < 2; attempt++) {
      await expect(api.overview(firstAssessment, 30, signal())).rejects.toMatchObject({ kind: "invalid" })
    }
  })

  it("aborts a hanging request on timeout", async () => {
    vi.stubGlobal("fetch", vi.fn((_url: string, options: RequestInit) => new Promise((_resolve, reject) => {
      options.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true })
    })))
    await expect(createDashboardClient(base, 5).assessments(signal())).rejects.toMatchObject({ kind: "timeout" })
  })

  it.each(["https://192.0.2.1:8765", "http://127.0.0.1:8765@host.test", "http://127.0.0.1:8765/path", "http://127.0.0.1:99999"])(
    "rejects invalid API base %s without making a request", async (unsafeBase) => {
      const fetch = vi.fn()
      vi.stubGlobal("fetch", fetch)
      await expect(createDashboardClient(unsafeBase).assessments(signal())).rejects.toMatchObject({ kind: "configuration" })
      expect(fetch).not.toHaveBeenCalled()
    },
  )
})
