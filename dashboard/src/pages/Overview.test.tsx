import { act, render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router-dom"
import { describe, expect, it, vi } from "vitest"
import { App } from "../App"
import { assessmentPage, firstAssessment, hostnamePage, overviewFixture, secondAssessment } from "../test/apiFixtures"

vi.mock("../charts/EvidenceChart", () => ({ EvidenceChart: () => <p>Mock evidence chart</p> }))

function mount(selected?: string) {
  render(<MemoryRouter initialEntries={[selected ? `/?overviewAssessment=${selected}` : "/"]}><App /></MemoryRouter>)
  return userEvent.setup()
}

describe("live overview", () => {
  it("lists actual assessments, switches metrics and keeps the assessment selection through navigation", async () => {
    const empty = overviewFixture(secondAssessment)
    empty.totals = { accepted_hostnames: 0, hostname_rejection_decisions: 0, http_observations: 0, hostnames_with_http: 0, hostnames_without_http: 0, audit_events: 0 }
    empty.http_response_counts = { "1xx": 0, "2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0 }
    empty.endpoint_outcomes = { reachable: 0, unreachable: 0, failed: 0 }
    empty.hostname_sources = []
    empty.daily_counts = []
    empty.recent_audit = []
    vi.stubGlobal("fetch", vi.fn(async (url: string) => Response.json(
      new URL(url).pathname.endsWith("/hostnames") ? hostnamePage(secondAssessment) :
        url.includes(firstAssessment.assessment_id) ? overviewFixture() :
        url.includes(secondAssessment.assessment_id) ? empty : assessmentPage(),
    )))
    const user = mount()
    await screen.findByRole("heading", { name: "Select an assessment" })
    const selector = screen.getByRole("combobox", { name: "Assessment" })
    expect(within(selector).getByRole("option", { name: /11111111.*rev 2/ })).toBeVisible()
    expect(within(selector).queryByRole("option", { name: /sample/i })).not.toBeInTheDocument()
    await user.selectOptions(selector, firstAssessment.assessment_id)
    await screen.findByRole("heading", { name: "Assessment summary" })
    expect(within(screen.getByRole("banner")).getByText("Revision 2")).toBeVisible()
    expect(screen.getByText("No observation").parentElement).toHaveTextContent("16")
    expect(screen.getByText("Reported unreachable").parentElement).toHaveTextContent("1")
    expect(screen.getByText("Reported reachable").parentElement).toHaveTextContent("2")
    expect(screen.getByText("4xx").parentElement).toHaveTextContent("1")
    expect(screen.getByText("5xx").parentElement).toHaveTextContent("1")
    await user.selectOptions(selector, secondAssessment.assessment_id)
    expect(await screen.findByText("No HTTP observations have been recorded.")).toBeVisible()
    expect(screen.getByText(/No accepted hostname findings/)).toBeVisible()
    expect(within(screen.getByRole("banner")).getByText("Revision 7")).toBeVisible()
    await user.click(screen.getByRole("link", { name: "Hostnames" }))
    expect(screen.getByRole("combobox", { name: "Assessment" })).toHaveValue(secondAssessment.assessment_id)
    expect(await screen.findByRole("table", { name: "Hostname inventory" })).toBeVisible()
    await user.click(screen.getByRole("link", { name: "Overview" }))
    expect(await screen.findByText("No HTTP observations have been recorded.")).toBeVisible()
    expect(screen.getByRole("combobox", { name: "Assessment" })).toHaveValue(secondAssessment.assessment_id)
  })

  it("shows loading and the empty database state", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json(assessmentPage([]))))
    mount()
    expect(screen.getByRole("status")).toHaveTextContent("Loading local assessments")
    expect(await screen.findByRole("heading", { name: "No assessments available" })).toBeVisible()
    expect(screen.queryByText("Accepted hostnames")).not.toBeInTheDocument()
  })

  it("retries list and overview errors without falling back to samples", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new Error("hidden detail"))
      .mockResolvedValueOnce(Response.json(assessmentPage()))
      .mockResolvedValueOnce(Response.json({ detail: "hidden detail" }, { status: 503 }))
      .mockResolvedValueOnce(Response.json(overviewFixture())))
    const user = mount(firstAssessment.assessment_id)
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach the local dashboard backend")
    expect(screen.queryByText("Sample assessment")).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Retry" }))
    expect(await screen.findByRole("heading", { name: "Could not load assessment overview" })).toBeVisible()
    expect(screen.getByRole("alert")).not.toHaveTextContent("hidden detail")
    await user.click(screen.getByRole("button", { name: "Retry" }))
    expect(await screen.findByRole("heading", { name: "Assessment summary" })).toBeVisible()
  })

  it("ignores a previous assessment response even if fetch completes after cancellation", async () => {
    let finishFirst!: (response: Response) => void
    let finishSecond!: (response: Response) => void
    const first = new Promise<Response>((resolve) => { finishFirst = resolve })
    const second = new Promise<Response>((resolve) => { finishSecond = resolve })
    const fetch = vi.fn((url: string, _options: RequestInit) => {
      if (url.includes(firstAssessment.assessment_id)) return first
      if (url.includes(secondAssessment.assessment_id)) return second
      return Promise.resolve(Response.json(assessmentPage()))
    })
    vi.stubGlobal("fetch", fetch)
    const user = mount(firstAssessment.assessment_id)
    await screen.findByRole("option", { name: /11111111/ })
    expect(screen.getByRole("status")).toHaveTextContent("Loading assessment overview")
    await user.selectOptions(screen.getByRole("combobox", { name: "Assessment" }), secondAssessment.assessment_id)
    expect(screen.queryByRole("heading", { name: "Assessment summary" })).not.toBeInTheDocument()
    expect(fetch.mock.calls.find(([url]) => url.includes(firstAssessment.assessment_id))?.[1].signal?.aborted).toBe(true)
    await act(async () => finishSecond(Response.json(overviewFixture(secondAssessment))))
    await act(async () => finishFirst(Response.json(overviewFixture())))
    expect(within(screen.getByRole("banner")).getByText("Revision 7")).toBeVisible()
    expect(screen.getByText("Assessment 22222222")).toBeVisible()
    expect(screen.queryByText("Assessment 11111111")).not.toBeInTheDocument()
  })
})
