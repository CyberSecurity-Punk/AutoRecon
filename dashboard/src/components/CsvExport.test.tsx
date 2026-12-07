import { act, render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import type { ExportRequest } from "../services/csvExport"
import { firstAssessment, hostnamePage, secondAssessment } from "../test/apiFixtures"
import { CsvExport } from "./CsvExport"

const request: ExportRequest = { dataset: "hostnames", assessment: firstAssessment, query: { sort: "hostname", direction: "asc" } }

describe("export controls", () => {
  it("cancels an in-flight export and ignores a late response on an assessment switch", async () => {
    let finish!: (response: Response) => void
    const fetch = vi.fn((_path: string, _options: RequestInit) => new Promise<Response>((resolve) => { finish = resolve }))
    vi.stubGlobal("fetch", fetch)
    const user = userEvent.setup()
    const { rerender } = render(<CsvExport enabled request={request} />)
    await user.click(screen.getByRole("button", { name: "Export CSV" }))
    expect(screen.getByText("Loading matching records…")).toBeVisible()
    expect(screen.getByRole("button", { name: "Cancel export" })).toBeVisible()
    rerender(<CsvExport enabled request={{ ...request, assessment: secondAssessment }} />)
    expect(fetch.mock.calls[0][1].signal?.aborted).toBe(true)
    await act(async () => finish(Response.json(hostnamePage())))
    expect(screen.getByText("Export cancelled because the view changed.")).toBeVisible()
    expect(screen.queryByText(/download started/)).not.toBeInTheDocument()
  })

  it("cancels through the keyboard and returns focus to the export button", async () => {
    const fetch = vi.fn((_path: string, options: RequestInit) => new Promise<Response>((_resolve, reject) => {
      options.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")), { once: true })
    }))
    vi.stubGlobal("fetch", fetch)
    const user = userEvent.setup()
    render(<CsvExport enabled request={request} />)
    const button = screen.getByRole("button", { name: "Export CSV" })
    await user.tab()
    expect(button).toHaveFocus()
    await user.keyboard("{Enter}")
    expect(screen.getByRole("button", { name: "Cancel export" })).toHaveFocus()
    await user.keyboard("{Enter}")
    expect(screen.getByText("Export cancelled.")).toBeVisible()
    expect(button).toHaveFocus()
    expect(fetch.mock.calls[0][1].signal?.aborted).toBe(true)
  })

  it("reports a safe error and allows another attempt", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ detail: "C:/private/db.sqlite" }, { status: 503 })))
    const user = userEvent.setup()
    render(<CsvExport enabled request={request} />)
    const button = screen.getByRole("button", { name: "Export CSV" })
    await user.click(button)
    expect(await screen.findByRole("alert")).toHaveTextContent("The local backend could not complete the request.")
    expect(screen.getByRole("alert")).not.toHaveTextContent("C:/private")
    expect(button).toHaveAttribute("aria-disabled", "false")
  })
})
