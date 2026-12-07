import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router-dom"
import { describe, expect, it, vi } from "vitest"
import { App } from "./App"
import { assessmentPage } from "./test/apiFixtures"

function mount(route = "/") {
  render(<MemoryRouter initialEntries={[route]}><App /></MemoryRouter>)
  return userEvent.setup()
}

describe("dashboard preview navigation", () => {
  it("opens all four pages and marks the current navigation item", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json(assessmentPage([]))))
    const user = mount()
    const navigation = within(screen.getByRole("navigation", { name: "Dashboard navigation" }))
    for (const title of ["Overview", "Hostnames", "HTTP Observations", "Audit"]) {
      const link = navigation.getByRole("link", { name: title })
      await user.click(link)
      expect(screen.getByRole("heading", { name: title, level: 1 })).toBeVisible()
      expect(link).toHaveAttribute("aria-current", "page")
    }
    await user.click(screen.getByRole("button", { name: "Collapse sidebar" }))
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toBeVisible()
  })

  it("switches assessments, clears selection and displays the selected revision", async () => {
    const user = mount("/hostnames")
    await user.click(screen.getByRole("button", { name: "Details for api.example.test" }))
    expect(screen.getByRole("complementary", { name: "api.example.test" })).toBeVisible()
    await user.selectOptions(screen.getByRole("combobox", { name: "Assessment" }), "sample-02")
    expect(screen.queryByRole("complementary", { name: "api.example.test" })).not.toBeInTheDocument()
    const row = within(screen.getByRole("row", { name: /archive\.example\.test/ }))
    expect(row.getByText("Revision 1")).toBeVisible()
    expect(row.getByText("No observation")).toBeVisible()
    await user.selectOptions(screen.getByRole("combobox", { name: "Assessment" }), "")
    expect(screen.getByRole("heading", { name: "Select an assessment" })).toBeVisible()
  })

  it("supports filtering, paging and closing a detail panel", async () => {
    const user = mount("/hostnames")
    await user.click(screen.getByRole("button", { name: "Next page" }))
    expect(screen.getByText("Showing 6–9 of 9")).toBeVisible()
    await user.type(screen.getByRole("searchbox", { name: "Search hostnames" }), "assets")
    await user.selectOptions(screen.getByRole("combobox", { name: "HTTP evidence" }), "missing")
    expect(screen.getByText("Showing 1–1 of 1")).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Details for assets.example.test" }))
    const details = screen.getByRole("complementary", { name: "assets.example.test" })
    expect(within(details).getByText("No observation")).toBeVisible()
    await user.click(within(details).getByRole("button", { name: "Close details" }))
    expect(details).not.toBeInTheDocument()
  })

  it("preserves 403 and 503 as reported HTTP responses", async () => {
    const user = mount("/observations")
    const statusFilter = screen.getByRole("combobox", { name: "HTTP status" })
    for (const status of ["403", "503"]) {
      await user.selectOptions(statusFilter, status)
      const table = within(screen.getByRole("table", { name: "HTTP observations" }))
      expect(table.getByText(status)).toBeVisible()
      expect(table.getByText("Reported reachable")).toBeVisible()
      expect(table.queryByText("Reported unreachable")).not.toBeInTheDocument()
    }
  })

  it("opens hostname rejection decisions in the scoped audit view", async () => {
    const user = mount("/hostnames")
    await user.click(screen.getByRole("link", { name: "View hostname rejections" }))
    expect(screen.getByRole("combobox", { name: "Decision" })).toHaveValue("Denied")
    expect(screen.getByRole("combobox", { name: "Event type" })).toHaveValue("Hostname import")
    expect(screen.getByText("Hostname outside pinned scope")).toBeVisible()
    expect(screen.queryByText("Peer evidence did not match")).not.toBeInTheDocument()
  })

  it("recovers from an invalid assessment and refreshes the preview locally", async () => {
    const fetch = vi.fn()
    vi.stubGlobal("fetch", fetch)
    const user = mount("/hostnames?assessment=invalid")
    expect(screen.getByRole("alert")).toHaveTextContent("unavailable")
    await user.click(screen.getByRole("button", { name: "Reset assessment" }))
    await user.type(screen.getByRole("searchbox", { name: "Search hostnames" }), "api")
    await user.click(screen.getByRole("button", { name: "Refresh preview" }))
    expect(screen.getByRole("status")).toHaveTextContent("Refreshing preview")
    expect(await screen.findByRole("table", { name: "Hostname inventory" })).toBeVisible()
    expect(screen.getByRole("searchbox", { name: "Search hostnames" })).toHaveValue("api")
    expect(fetch).not.toHaveBeenCalled()
  })
})
