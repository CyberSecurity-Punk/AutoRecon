import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router-dom"
import { describe, expect, it, vi } from "vitest"
import { App } from "./App"
import { assessmentPage, auditPage, firstAssessment } from "./test/apiFixtures"

function mount(route = "/") {
  render(<MemoryRouter initialEntries={[route]}><App /></MemoryRouter>)
  return userEvent.setup()
}

describe("dashboard navigation", () => {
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

  it("recovers from an unavailable assessment using the shared local selector", async () => {
    const fetch = vi.fn(async (address: string) => Response.json(
      new URL(address).pathname === "/api/assessments" ? assessmentPage() : auditPage(),
    ))
    vi.stubGlobal("fetch", fetch)
    const user = mount("/audit?overviewAssessment=unavailable")
    expect(await screen.findByRole("heading", { name: "Assessment unavailable" })).toBeVisible()
    expect(fetch).toHaveBeenCalledTimes(1)
    await user.selectOptions(screen.getByRole("combobox", { name: "Assessment" }), firstAssessment.assessment_id)
    expect(await screen.findByRole("table", { name: "Audit records" })).toBeVisible()
    expect(screen.getByText("Local assessment data")).toBeVisible()
  })
})
