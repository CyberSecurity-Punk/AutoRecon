import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router-dom"
import { describe, expect, it, vi } from "vitest"
import { App } from "../App"
import { assessmentPage, firstAssessment, hostnamePage, hostnameRow, observationPage, observationRow, overviewFixture, secondAssessment } from "../test/apiFixtures"

vi.mock("recharts", () => {
  const hidden = () => null
  return { Bar: hidden, BarChart: hidden, CartesianGrid: hidden, ResponsiveContainer: hidden, Tooltip: hidden, XAxis: hidden, YAxis: hidden }
})

function mount() {
  render(<MemoryRouter initialEntries={[`/observations?overviewAssessment=${firstAssessment.assessment_id}`]}><App /></MemoryRouter>)
  return userEvent.setup()
}

const table = () => screen.findByRole("table", { name: "HTTP observations" })

describe("live HTTP observations", () => {
  it("shows actual HTTP status, outcome, timing, TLS and pinned revision", async () => {
    const rows = [
      observationRow(),
      observationRow({ observation_id: 2, http_status: 503 }),
      observationRow({ observation_id: 3, hostname: "offline.example.test", scheme: "http", port: 80,
        http_status: null, outcome: "unreachable", tls_status: "not_applicable", final_origin: null }),
      observationRow({ observation_id: 4, hostname: "failed.example.test", http_status: null, outcome: "failed", final_origin: null }),
    ]
    vi.stubGlobal("fetch", vi.fn(async (address: string) => {
      const { pathname } = new URL(address)
      if (pathname === "/api/assessments") return Response.json(assessmentPage())
      if (pathname.endsWith("/overview")) return Response.json(overviewFixture())
      if (pathname.endsWith("/hostnames")) return Response.json(hostnamePage(firstAssessment, [hostnameRow("unobserved.example.test")]))
      return Response.json(observationPage(firstAssessment, rows))
    }))

    const user = mount()
    const evidence = within(await table())
    for (const status of [403, 503]) {
      const row = within(evidence.getByRole("row", { name: new RegExp(`\\b${status}\\b`) }))
      expect(row.getByText("Reported reachable")).toBeVisible()
      expect(row.getByText("Revision 2")).toBeVisible()
      expect(row.getByText("12.5 ms")).toBeVisible()
      expect(row.getByText("Not recorded")).toBeVisible()
    }
    expect(evidence.getByText("Reported unreachable")).toBeVisible()
    expect(evidence.getByText("Reported failed")).toBeVisible()
    expect(evidence.queryByText("unobserved.example.test")).not.toBeInTheDocument()
    await user.click(evidence.getByRole("button", { name: /503, observation 2/ }))
    const drawer = within(screen.getByRole("complementary", { name: "api.example.test" }))
    expect(drawer.getByText(firstAssessment.assessment_id)).toBeVisible()
    expect(drawer.getByText("https://api.example.test:443")).toBeVisible()
    expect(drawer.queryByRole("link")).not.toBeInTheDocument()
    await user.click(screen.getByRole("link", { name: "Hostnames" }))
    expect(await screen.findByText("unobserved.example.test")).toBeVisible()
    expect(within(screen.getByRole("table")).getByText("No observation")).toBeVisible()
    expect(screen.getByRole("combobox", { name: "Assessment" })).toHaveValue(firstAssessment.assessment_id)
  })

  it("uses the overview aggregates for charts and labels their limitations", async () => {
    const summary = overviewFixture()
    summary.totals.http_observations = 42
    summary.endpoint_outcomes = { reachable: 12, unreachable: 3, failed: 4 }
    summary.daily_counts[0].http_observations = 20
    vi.stubGlobal("fetch", vi.fn(async (address: string) => {
      const { pathname } = new URL(address)
      if (pathname === "/api/assessments") return Response.json(assessmentPage())
      return Response.json(pathname.endsWith("/overview") ? summary : observationPage())
    }))
    mount()
    expect((await screen.findByText("Stored HTTP observations")).parentElement).toHaveTextContent("42")
    expect(await screen.findByText("Jun 1: 20 HTTP observations.")).toBeInTheDocument()
    const charts = within(screen.getByRole("region", { name: "Assessment-wide observation charts" }))
    expect(charts.getByText("Reported reachable").parentElement).toHaveTextContent("12")
    expect(charts.getByText(/status-family aggregate can undercount/)).toBeVisible()
  })

  it("sends exact search, status, scheme, outcome, TLS and UTC date filters and distinguishes zero matches", async () => {
    const queries: URLSearchParams[] = []
    vi.stubGlobal("fetch", vi.fn(async (address: string) => {
      const url = new URL(address)
      if (url.pathname === "/api/assessments") return Response.json(assessmentPage())
      if (url.pathname.endsWith("/overview")) return Response.json(overviewFixture())
      const q = url.searchParams
      queries.push(q)
      return Response.json(observationPage(firstAssessment, q.has("hostname") ? [] : [observationRow()]))
    }))
    const user = mount()
    await table()
    await user.type(screen.getByRole("searchbox", { name: "Exact hostname" }), "API.example.test.")
    await screen.findByRole("heading", { name: "No matching observations" })
    expect(queries.filter((query) => query.has("hostname")).map((query) => query.get("hostname"))).toEqual(["api.example.test"])
    await user.selectOptions(screen.getByRole("combobox", { name: "Scheme" }), "https")
    await user.selectOptions(screen.getByRole("combobox", { name: "Reported outcome" }), "failed")
    await user.selectOptions(screen.getByRole("combobox", { name: "TLS status" }), "unknown")
    await user.selectOptions(screen.getByRole("combobox", { name: "Status family" }), "5xx")
    await user.type(screen.getByRole("searchbox", { name: "Exact HTTP status" }), "503")
    await waitFor(() => expect(queries.at(-1)?.get("http_status")).toBe("503"))
    await user.click(screen.getByText("Date range", { exact: true }))
    fireEvent.change(screen.getByLabelText("From (UTC)"), { target: { value: "2026-06-01" } })
    fireEvent.change(screen.getByLabelText("Through (UTC)"), { target: { value: "2026-06-07" } })
    await waitFor(() => expect(Object.fromEntries(queries.at(-1)!)).toMatchObject({
      page: "1", hostname: "api.example.test", scheme: "https", outcome: "failed", tls_status: "unknown",
      status_family: "5xx", http_status: "503", from: "2026-06-01T00:00:00.000Z", to: "2026-06-08T00:00:00.000Z",
    }))
    const chart = within(screen.getByRole("region", { name: "Assessment-wide observation charts" }))
    expect(chart.getByText("Stored HTTP observations").parentElement).toHaveTextContent("3")
  })

  it("sorts and pages on the server, then resets to page one when a filter changes", async () => {
    const queries: URLSearchParams[] = []
    vi.stubGlobal("fetch", vi.fn(async (address: string) => {
      const url = new URL(address)
      if (url.pathname === "/api/assessments") return Response.json(assessmentPage())
      if (url.pathname.endsWith("/overview")) return Response.json(overviewFixture())
      const q = url.searchParams
      queries.push(q)
      const page = Number(q.get("page"))
      const size = Number(q.get("page_size"))
      const total = size === 5 ? 6 : 1
      const rows = Array.from({ length: Math.min(size, total - (page - 1) * size) }, (_, index) => observationRow({ observation_id: index + 1 }))
      return Response.json(observationPage(firstAssessment, rows, page, size, total))
    }))

    const user = mount()
    await user.click(within(await table()).getByRole("button", { name: "HTTP status" }))
    expect(queries.at(-1)?.get("sort")).toBe("http_status")
    expect(queries.at(-1)?.get("direction")).toBe("asc")
    await user.click(within(await table()).getByRole("button", { name: "HTTP status" }))
    expect(queries.at(-1)?.get("direction")).toBe("desc")
    await user.selectOptions(await screen.findByRole("combobox", { name: "Rows per page" }), "5")
    expect(await screen.findByText("Showing 1–5 of 6")).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Next page" }))
    expect(await screen.findByText("Showing 6–6 of 6")).toBeVisible()
    await user.selectOptions(screen.getByRole("combobox", { name: "Scheme" }), "https")
    expect(await screen.findByText("Showing 1–5 of 6")).toBeVisible()
    expect(queries.at(-1)?.get("page")).toBe("1")
  })

  it("ignores superseded filters and assessments and closes the previous observation drawer", async () => {
    let finish!: (response: Response) => void
    const delayed = new Promise<Response>((resolve) => { finish = resolve })
    const fetch = vi.fn(async (address: string, _request: RequestInit) => {
      const url = new URL(address)
      if (url.pathname === "/api/assessments") return Response.json(assessmentPage())
      const assessment = url.pathname.includes(secondAssessment.assessment_id) ? secondAssessment : firstAssessment
      if (url.pathname.endsWith("/overview")) return Response.json(overviewFixture(assessment))
      if (url.searchParams.get("scheme") === "http") return delayed
      return Response.json(observationPage(assessment, [
        observationRow({ hostname: assessment === firstAssessment ? "api.example.test" : "second.example.test" }),
      ]))
    })
    vi.stubGlobal("fetch", fetch)
    const user = mount()
    await user.click(within(await table()).getByRole("button", { name: /Details for api.example.test/ }))
    await user.selectOptions(screen.getByRole("combobox", { name: "Scheme" }), "http")
    expect(screen.getByText("Loading HTTP observations…")).toBeVisible()
    expect(screen.queryByRole("complementary", { name: "api.example.test" })).not.toBeInTheDocument()
    await user.selectOptions(screen.getByRole("combobox", { name: "Scheme" }), "https")
    expect(await within(await table()).findByText("api.example.test")).toBeVisible()
    expect(fetch.mock.calls.find(([address]) => new URL(address).searchParams.get("scheme") === "http")?.[1].signal?.aborted).toBe(true)
    await user.click(screen.getByRole("button", { name: /Details for api.example.test/ }))
    await user.selectOptions(screen.getByRole("combobox", { name: "Assessment" }), secondAssessment.assessment_id)
    expect(await within(await table()).findByText("second.example.test")).toBeVisible()
    await act(async () => finish(Response.json(observationPage())))
    expect(within(await table()).getByText("Revision 7")).toBeVisible()
    expect(screen.queryByText("api.example.test")).not.toBeInTheDocument()
    expect(screen.queryByRole("complementary", { name: "api.example.test" })).not.toBeInTheDocument()
  })

  it("shows independent loading and retry states, then a real empty assessment", async () => {
    const summary = overviewFixture()
    summary.totals.http_observations = 0
    summary.daily_counts[0].http_observations = 0
    summary.endpoint_outcomes = { reachable: 0, unreachable: 0, failed: 0 }
    let charts = 0
    let pages = 0
    vi.stubGlobal("fetch", vi.fn(async (address: string) => {
      const { pathname } = new URL(address)
      if (pathname === "/api/assessments") return Response.json(assessmentPage())
      const chart = pathname.endsWith("/overview")
      const attempt = chart ? ++charts : ++pages
      return attempt === 1 ? Response.json({ detail: "hidden path" }, { status: 503 })
        : Response.json(chart ? summary : observationPage(firstAssessment, []))
    }))
    const user = mount()
    expect(screen.getByText("Loading local assessments…")).toBeVisible()
    expect(await screen.findByRole("heading", { name: "Could not load HTTP observations" })).toBeVisible()
    expect(screen.getByRole("heading", { name: "Could not load observation charts" })).toBeVisible()
    expect(screen.queryByText(/hidden path|Sample assessment/)).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Retry charts" }))
    expect(await screen.findByText("No HTTP observations recorded in this period.")).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Retry observations" }))
    expect(await screen.findByRole("heading", { name: "No HTTP observations" })).toBeVisible()
    expect(screen.queryByRole("table", { name: "HTTP observations" })).not.toBeInTheDocument()
    const chartsRegion = within(screen.getByRole("region", { name: "Assessment-wide observation charts" }))
    expect(chartsRegion.queryByText("Reported unreachable")).not.toBeInTheDocument()
  })
})
