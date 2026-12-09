import { describe, expect, it, vi } from "vitest"
import { auditEvent, auditPage, firstAssessment, hostnamePage, hostnameRow, observationPage, observationRow, secondAssessment } from "../test/apiFixtures"
import { createCsvExport, csvLine, exportFilters } from "./csvExport"
import type { ExportRequest } from "./csvExport"

function readBytes(blob: Blob): Promise<Uint8Array> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(new Uint8Array(reader.result as ArrayBuffer))
    reader.onerror = () => reject(reader.error)
    reader.readAsArrayBuffer(blob)
  })
}

const scopedHostnames: ExportRequest = {
  assessment: firstAssessment, dataset: "hostnames",
  query: exportFilters({ q: "example.test", source: "file", decision: "accepted", has_observation: false,
    sort: "first_seen_at", direction: "desc", page: 4, page_size: 25 }),
}

function hostPage(page: number, prefix = "host", total = 101) {
  const count = Math.min(100, total - (page - 1) * 100)
  const rows = Array.from({ length: count }, (_, index) => hostnameRow(`${prefix}-${(page - 1) * 100 + index}.example.test`))
  return hostnamePage(firstAssessment, rows, page, 100, total)
}

describe("CSV fields", () => {
  it.each(["=1", "+1", "-1", "@x", "  =1", "\t\r\n@x", "\uFEFF\u200B\u0000-1", "　＋x"])(
    "neutralizes a spreadsheet prefix after whitespace or control characters", (value) => {
      expect(csvLine([value])).toBe(`"'${value}"\r\n`)
    },
  )

  it("quotes CSV punctuation and preserves text, typed zero, booleans and absent fields", () => {
    expect(csvLine(['abc, "café"\nnext', "  text ", 0, -1, false, null]))
      .toBe('"abc, ""café""\nnext","  text ","0","-1","false",""\r\n')
  })
})

describe("scoped CSV exports", () => {
  it("starts at page one, preserves filters and scope, and verifies all matching pages", async () => {
    const fetch = vi.fn(async (address: string) => Response.json(hostPage(Number(new URL(address).searchParams.get("page")))))
    vi.stubGlobal("fetch", fetch)
    const progress = vi.fn()
    const { blob, total } = await createCsvExport(scopedHostnames, new AbortController().signal, progress)
    const bytes = await readBytes(blob)
    const csv = new TextDecoder().decode(bytes)
    expect(Array.from(bytes.slice(0, 3))).toEqual([239, 187, 191])
    expect(blob.type).toBe("text/csv;charset=utf-8")
    expect(total).toBe(101)
    const lines = csv.trimEnd().split("\r\n")
    expect(lines).toHaveLength(102)
    expect(lines[0]).toContain('"assessment_id","scope_revision","hostname"')
    expect(lines[101]).toContain(`"${firstAssessment.assessment_id}","2","host-100.example.test"`)
    expect(csv).not.toContain(secondAssessment.assessment_id)
    const requests = fetch.mock.calls.map(([address]) => new URL(address))
    expect(requests.map((url) => url.searchParams.get("page"))).toEqual(["1", "2", "2", "1"])
    for (const url of requests) {
      expect(url.pathname).toBe(`/api/assessments/${firstAssessment.assessment_id}/hostnames`)
      expect(Object.fromEntries(url.searchParams)).toMatchObject({
        q: "example.test", source: "file", has_observation: "false", decision: "accepted",
        sort: "first_seen_at", direction: "desc", page_size: "100",
      })
    }
    expect(progress).toHaveBeenLastCalledWith({ phase: "Checking", page: 1, pages: 2 })
  })

  it("keeps precise UTC timestamps and omits sensitive fields from HTTP exports", async () => {
    const secret = "SECRET_FROM_REDACTED_OR_NONEXPORT_FIELDS"
    const observed_at = "2026-06-01T04:05:06.123456+02:00"
    const row = observationRow({ observed_at, http_status: 503, source: secret, final_origin: secret })
    const actual = new URL("http://127.0.0.1")
    const fetch = vi.fn(async (address: string) => {
      actual.search = new URL(address).search
      return Response.json({ ...observationPage(firstAssessment, [row], 1, 100),
        items: [{ ...row, raw_headers: { Authorization: secret } }] })
    })
    vi.stubGlobal("fetch", fetch)
    const request: ExportRequest = { assessment: firstAssessment, dataset: "http-observations",
      query: { sort: "http_status", direction: "asc", http_status: 503, tls_status: "unknown" } }
    const { blob } = await createCsvExport(request, new AbortController().signal, vi.fn())
    const csv = new TextDecoder().decode(await readBytes(blob))
    expect(csv).toContain('"503","reachable","12.5","unknown","","2026-06-01T02:05:06.123456Z"')
    expect(csv).not.toContain(secret)
    expect(csv).not.toMatch(/source|final_origin|headers/)
    expect(Object.fromEntries(actual.searchParams)).toMatchObject({ http_status: "503", tls_status: "unknown", page_size: "100" })
  })

  it("leaves redacted audit codes and absent decisions blank", async () => {
    const row = auditEvent({ allowed: null })
    const fetch = vi.fn().mockResolvedValue(Response.json({ ...auditPage(firstAssessment, [row], 1, 100),
      items: [{ ...row, reason: "C:/private/file.sqlite", kind: "sensitive" }] }))
    vi.stubGlobal("fetch", fetch)
    const { blob } = await createCsvExport({ assessment: firstAssessment, dataset: "audit",
      query: { direction: "desc", decision: "unrecorded" } }, new AbortController().signal, vi.fn())
    const csv = new TextDecoder().decode(await readBytes(blob))
    expect(csv).toContain('"2026-06-01T00:00:00Z","","",""')
    expect(csv).not.toMatch(/private|sensitive/)
    const url = new URL(fetch.mock.calls[0][0])
    expect(url.searchParams.get("revision")).toBe("2")
    expect(url.searchParams.get("decision")).toBe("unrecorded")
  })

  it("rejects wrong assessment/revision, inconsistent totals, and changed rows at the same total", async () => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(Response.json(hostPage(1)))
      .mockResolvedValueOnce(Response.json({ ...hostPage(2), assessment_id: secondAssessment.assessment_id, revision: 7 }))
      .mockResolvedValueOnce(Response.json(hostPage(1)))
      .mockResolvedValueOnce(Response.json(hostPage(2, "host", 102)))
      .mockResolvedValueOnce(Response.json(hostPage(1)))
      .mockResolvedValueOnce(Response.json(hostPage(2)))
      .mockResolvedValueOnce(Response.json(hostPage(2)))
      .mockResolvedValueOnce(Response.json(hostPage(1, "changed")))
    vi.stubGlobal("fetch", fetch)
    const run = () => createCsvExport(scopedHostnames, new AbortController().signal, vi.fn())
    await expect(run()).rejects.toMatchObject({ kind: "invalid" })
    await expect(run()).rejects.toThrow("records changed")
    await expect(run()).rejects.toThrow("records changed")
  })

  it("stops before an out-of-range page or after cancellation", async () => {
    let finish!: (value: Response) => void
    const held = new Promise<Response>((resolve) => { finish = resolve })
    const fetch = vi.fn().mockResolvedValueOnce(Response.json(hostPage(1, "host", 1_000_001))).mockReturnValueOnce(held)
    vi.stubGlobal("fetch", fetch)
    await expect(createCsvExport(scopedHostnames, new AbortController().signal, vi.fn())).rejects.toThrow("paging limit")
    const controller = new AbortController()
    const exportInProgress = createCsvExport(scopedHostnames, controller.signal, vi.fn())
    controller.abort()
    finish(Response.json(hostPage(1)))
    await expect(exportInProgress).rejects.toMatchObject({ name: "AbortError" })
    expect(fetch).toHaveBeenCalledTimes(2)
  })

  it("stops when one identity appears on two pages", async () => {
    const first = hostPage(1)
    const duplicate = { ...hostPage(2), items: [first.items[0]] }
    const fetch = vi.fn().mockResolvedValueOnce(Response.json(first)).mockResolvedValueOnce(Response.json(duplicate))
    vi.stubGlobal("fetch", fetch)
    await expect(createCsvExport(scopedHostnames, new AbortController().signal, vi.fn())).rejects.toThrow("records changed")
    expect(fetch).toHaveBeenCalledTimes(2)
  })

  it("cancels during verification and stops before requesting another page", async () => {
    let beginVerification!: () => void
    let finish!: (value: Response) => void
    const verification = new Promise<void>((resolve) => { beginVerification = resolve })
    const held = new Promise<Response>((resolve) => { finish = resolve })
    const fetch = vi.fn().mockResolvedValueOnce(Response.json(hostPage(1)))
      .mockResolvedValueOnce(Response.json(hostPage(2))).mockImplementationOnce(() => {
        beginVerification()
        return held
      })
    vi.stubGlobal("fetch", fetch)
    const controller = new AbortController()
    const result = createCsvExport(scopedHostnames, controller.signal, vi.fn())
    await verification
    controller.abort()
    finish(Response.json(hostPage(2)))
    await expect(result).rejects.toMatchObject({ name: "AbortError" })
    expect(fetch.mock.calls[2][1].signal.aborted).toBe(true)
    expect(fetch).toHaveBeenCalledTimes(3)
  })
})
