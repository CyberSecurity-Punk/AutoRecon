import { act, render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router-dom"
import { describe, expect, it, vi } from "vitest"
import { App } from "../App"
import { assessmentPage, firstAssessment, hostnameDetail, hostnamePage, hostnameRow, secondAssessment } from "../test/apiFixtures"

const route = `/hostnames?overviewAssessment=${firstAssessment.assessment_id}`

function mount() {
  render(<MemoryRouter initialEntries={[route]}><App /></MemoryRouter>)
  return userEvent.setup()
}

describe("live hostname inventory", () => {
  it("loads the next backend page then debounces literal search and returns to the first page", async () => {
    const queries: URLSearchParams[] = []
    const fetch = vi.fn(async (value: string) => {
      const url = new URL(value)
      if (url.pathname === "/api/assessments") return Response.json(assessmentPage())
      const query = url.searchParams
      queries.push(query)
      const page = Number(query.get("page"))
      const size = Number(query.get("page_size"))
      const hasFilter = query.has("q")
      const rows = hasFilter ? [hostnameRow()] : page === 1
        ? Array.from({ length: size }, (_, index) => hostnameRow(`host-${index}.example.test`))
        : [hostnameRow("next.example.test")]
      return Response.json(hostnamePage(firstAssessment, rows, page, size, hasFilter ? 1 : size + 1))
    })
    vi.stubGlobal("fetch", fetch)
    const user = mount()
    expect(await screen.findByText("Showing 1–25 of 26")).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Next page" }))
    expect(await screen.findByText("next.example.test")).toBeVisible()
    await user.type(screen.getByRole("searchbox", { name: "Search hostnames" }), "api&x")
    expect(await screen.findByText("api.example.test")).toBeVisible()
    expect(queries.filter((query) => query.has("q")).map((query) => query.get("q"))).toEqual(["api&x"])
    expect(queries.at(-1)?.get("page")).toBe("1")
  })

  it("sends exact source, HTTP evidence, decision, and sort options to the backend", async () => {
    const queries: URLSearchParams[] = []
    vi.stubGlobal("fetch", vi.fn(async (value: string) => {
      const url = new URL(value)
      if (url.pathname === "/api/assessments") return Response.json(assessmentPage())
      queries.push(url.searchParams)
      return Response.json(hostnamePage(firstAssessment, url.searchParams.get("decision") === "rejected" ? [] : [hostnameRow()],
        Number(url.searchParams.get("page")), Number(url.searchParams.get("page_size"))))
    }))
    const user = mount()
    await screen.findByRole("table", { name: "Hostname inventory" })
    await user.type(screen.getByRole("searchbox", { name: "Source" }), "In_Ventory")
    await waitFor(() => expect(queries.at(-1)?.get("source")).toBe("In_Ventory"))
    await user.selectOptions(screen.getByRole("combobox", { name: "HTTP evidence" }), "missing")
    expect(queries.at(-1)?.get("has_observation")).toBe("false")
    const firstSeen = () => screen.findByRole("button", { name: "First seen" })
    await user.click(await firstSeen())
    expect(queries.at(-1)?.get("sort")).toBe("first_seen_at")
    expect(queries.at(-1)?.get("direction")).toBe("asc")
    await user.click(await firstSeen())
    expect(queries.at(-1)?.get("direction")).toBe("desc")
    await user.selectOptions(await screen.findByRole("combobox", { name: "Rows per page" }), "5")
    expect(queries.at(-1)?.get("page_size")).toBe("5")
    await user.selectOptions(screen.getByRole("combobox", { name: "Decision" }), "rejected")
    expect(await screen.findByText("Rejected hostnames are not in the inventory")).toBeVisible()
    expect(queries.at(-1)?.get("decision")).toBe("rejected")
    expect(screen.queryByRole("table")).not.toBeInTheDocument()
  })

  it("renders pinned details, reported HTTP statuses, and separate pagination for provenance", async () => {
    const row = hostnameRow("api.example.test", 3)
    const without = hostnameRow("empty.example.test")
    const fetch = vi.fn(async (value: string) => {
      const url = new URL(value)
      if (url.pathname === "/api/assessments") return Response.json(assessmentPage())
      if (url.pathname.endsWith("/hostnames")) return Response.json(hostnamePage(firstAssessment, [row, without]))
      if (url.pathname.endsWith(without.hostname)) return Response.json(hostnameDetail(firstAssessment, without))
      const detail = hostnameDetail(firstAssessment, { ...row, provenance_count: 6 })
      const page = Number(url.searchParams.get("provenance_page"))
      detail.provenance = { ...detail.provenance, total: 6, page,
        items: page === 1 ? Array.from({ length: 5 }, (_, index) => ({ ...detail.provenance.items[0], source: `source-${index}` })) : detail.provenance.items }
      return Response.json(detail)
    })
    vi.stubGlobal("fetch", fetch)
    const user = mount()
    expect(within(await screen.findByRole("row", { name: /empty\.example\.test/ })).getByText("No observation")).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Details for api.example.test" }))
    const drawer = within(screen.getByRole("complementary", { name: "api.example.test" }))
    expect(await drawer.findByText("HTTPS · 403")).toBeVisible()
    expect(drawer.getByText("HTTPS · 503")).toBeVisible()
    expect(drawer.getAllByText(/Reported reachable/)).toHaveLength(2)
    expect(drawer.getByText(/Reported unreachable/)).toBeVisible()
    expect(drawer.getByText("Revision 2")).toBeVisible()
    expect(drawer.getByText(firstAssessment.assessment_id)).toBeVisible()
    const provenance = within(drawer.getByRole("navigation", { name: "Provenance pagination" }))
    await user.click(provenance.getByRole("button", { name: "Next page" }))
    expect(await drawer.findByText("Showing 6–6 of 6")).toBeVisible()
    expect(new URL(fetch.mock.calls.at(-1)![0]).searchParams.get("observation_page")).toBe("1")
    await user.click(drawer.getByRole("button", { name: "Close details" }))
    await user.click(screen.getByRole("button", { name: "Details for empty.example.test" }))
    expect(await within(screen.getByRole("complementary", { name: "empty.example.test" })).findByText("No observation")).toBeVisible()
  })

  it("clears the old drawer and ignores its delayed response after switching assessments", async () => {
    let finish!: (response: Response) => void
    const oldDetails = new Promise<Response>((resolve) => { finish = resolve })
    const fetch = vi.fn(async (value: string, _options: RequestInit) => {
      const url = new URL(value)
      if (url.pathname === "/api/assessments") return Response.json(assessmentPage())
      if (url.pathname.endsWith("/api.example.test")) return oldDetails
      if (url.pathname.includes(secondAssessment.assessment_id)) return Response.json(hostnamePage(secondAssessment, [hostnameRow("new.example.test")]))
      return Response.json(hostnamePage())
    })
    vi.stubGlobal("fetch", fetch)
    const user = mount()
    await user.click(await screen.findByRole("button", { name: "Details for api.example.test" }))
    expect(await screen.findByText("Loading hostname details…")).toBeVisible()
    await user.selectOptions(screen.getByRole("combobox", { name: "Assessment" }), secondAssessment.assessment_id)
    expect(await screen.findByText("new.example.test")).toBeVisible()
    expect(fetch.mock.calls.find(([url]) => url.endsWith("page_size=5"))?.[1].signal?.aborted).toBe(true)
    await act(async () => finish(Response.json(hostnameDetail())))
    expect(screen.queryByRole("complementary", { name: "api.example.test" })).not.toBeInTheDocument()
    expect(screen.queryByText("api.example.test")).not.toBeInTheDocument()
    expect(within(screen.getByRole("table")).getByText("Revision 7")).toBeVisible()
  })

  it("retries an unavailable inventory without showing sample rows", async () => {
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(Response.json(assessmentPage()))
      .mockResolvedValueOnce(Response.json({ detail: "hidden database path" }, { status: 503 }))
      .mockResolvedValueOnce(Response.json(hostnamePage(firstAssessment, []))))
    const user = mount()
    expect(await screen.findByRole("heading", { name: "Could not load hostnames" })).toBeVisible()
    expect(screen.getByRole("alert")).not.toHaveTextContent("hidden database path")
    expect(screen.queryByRole("table")).not.toBeInTheDocument()
    expect(screen.queryByText("Sample assessment")).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Retry" }))
    expect(await screen.findByRole("heading", { name: "No accepted hostnames" })).toBeVisible()
  })
})
