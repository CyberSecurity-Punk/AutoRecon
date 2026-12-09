import { readFile } from "node:fs/promises"
import { expect, test } from "@playwright/test"
import type { Page } from "@playwright/test"
import { assessmentPage, auditEvent, auditPage, firstAssessment, hostnameDetail, hostnamePage, hostnameRow, observationPage, observationRow, overviewFixture } from "../src/test/apiFixtures"

async function expectLayoutToFit(page: Page, width: number) {
  const layout = await page.evaluate((viewportWidth) => ({
    actual: document.documentElement.scrollWidth,
    outside: [...document.querySelectorAll("main *")].flatMap((element) => {
      if (element.closest(".table-scroll")) return []
      const bounds = element.getBoundingClientRect()
      return bounds.right > viewportWidth + 1 ? [element.tagName + "." + element.className] : []
    }).slice(0, 5),
  }), width)
  expect(layout.actual, `Overflow outside scrollable tables: ${layout.outside.join(", ")}`).toBeLessThanOrEqual(width + 1)
}

async function expectCsvDownload(page: Page, dataset: string, recorded: string) {
  const exportButton = page.getByRole("button", { name: "Export CSV" })
  await expect(exportButton).toBeEnabled()
  await exportButton.focus()
  await page.keyboard.press("Tab")
  await page.keyboard.press("Shift+Tab")
  await expect(exportButton).toBeFocused()
  await expect(exportButton).toHaveCSS("outline-style", "solid")
  const [download] = await Promise.all([page.waitForEvent("download"), page.keyboard.press("Enter")])
  expect(download.suggestedFilename()).toBe(`${dataset}-${firstAssessment.assessment_id}-rev-2.csv`)
  const downloaded = await download.path()
  expect(downloaded).not.toBeNull()
  const csv = await readFile(downloaded!, "utf8")
  expect(csv).toContain('"assessment_id","scope_revision"')
  expect(csv).toContain(`"${firstAssessment.assessment_id}","2"`)
  expect(csv).toContain(recorded)
  await expect(page.getByText(/CSV download started/)).toBeVisible()
}

for (const viewport of [{ width: 1440, height: 900 }, { width: 920, height: 900 }, { width: 390, height: 844 }]) {
  test(`dashboard stays local and fits a ${viewport.width}px viewport`, async ({ page }, testInfo) => {
    await page.setViewportSize(viewport)
    const outbound: string[] = []
    const apiRequests: string[] = []
    const exports: string[] = []
    const base = `/api/assessments/${firstAssessment.assessment_id}`
    const longHostname = `${"a".repeat(60)}.${"b".repeat(60)}.example.test`
    const longReason = "operator_acknowledgement_required"
    const responses: Record<string, unknown> = {
      "/api/assessments": assessmentPage(),
      [`${base}/overview`]: overviewFixture(),
      [`${base}/hostnames`]: hostnamePage(firstAssessment, [hostnameRow(), hostnameRow(longHostname)]),
      [`${base}/hostnames/api.example.test`]: hostnameDetail(),
      [`${base}/observations`]: observationPage(firstAssessment, [observationRow(), observationRow({ observation_id: 2, http_status: 503 })]),
      [`${base}/audit`]: auditPage(firstAssessment, [auditEvent(), auditEvent({ event_id: 2, reason: longReason })]),
    }
    await page.route("**/*", async (route) => {
      const url = new URL(route.request().url())
      if (url.origin === "http://127.0.0.1:4173") await route.continue()
      else if (url.origin === "http://127.0.0.1:8765" && route.request().method() === "GET" &&
        Object.hasOwn(responses, url.pathname)) {
        const body = responses[url.pathname]
        const exporting = url.searchParams.get("page_size") === "100" && url.pathname !== "/api/assessments"
        if (exporting) exports.push(url.pathname)
        else apiRequests.push(url.pathname)
        await route.fulfill({
          headers: { "Access-Control-Allow-Origin": "http://127.0.0.1:4173" },
          json: exporting ? { ...(body as object), page_size: 100 } : body,
        })
      }
      else { outbound.push(url.origin); await route.abort() }
    })
    const document = await page.goto("/")
    expect(document?.headers()["x-frame-options"]).toBe("DENY")
    await expect(page.locator('meta[http-equiv="Content-Security-Policy"]'))
      .toHaveAttribute("content", /connect-src http:\/\/127\.0\.0\.1:8765/)
    await expect(page.getByRole("option", { name: /11111111/ })).toBeAttached()
    await page.getByRole("combobox", { name: "Assessment" }).selectOption(firstAssessment.assessment_id)
    await expect(page.getByRole("heading", { name: "Assessment summary" })).toBeVisible()
    await expect(page.getByText("Local assessment data", { exact: true })).toBeVisible()
    await expect(page.locator(".recharts-wrapper")).toBeVisible()
    if (process.env.PLAYWRIGHT_CAPTURE === "1") {
      await page.screenshot({ path: testInfo.outputPath("overview.png"), fullPage: true })
    }
    await expectLayoutToFit(page, viewport.width)
    if (viewport.width < 768) {
      await page.getByRole("button", { name: "Open navigation" }).click()
      await expect(page.getByRole("dialog", { name: "Dashboard menu" })).toBeVisible()
    }
    await page.getByRole("link", { name: "Hostnames", exact: true }).click()
    await expect(page.getByRole("heading", { name: "Hostnames", exact: true, level: 1 })).toBeVisible()
    await expect(page.getByRole("table", { name: "Hostname inventory" })).toBeVisible()
    await expect(page.getByText(longHostname, { exact: true })).toHaveCSS("overflow-wrap", "anywhere")
    await expectCsvDownload(page, "hostnames", '"api.example.test"')
    await expectLayoutToFit(page, viewport.width)
    const opener = page.getByRole("button", { name: "Details for api.example.test" })
    await opener.focus()
    await page.keyboard.press("Enter")
    if (viewport.width < 1280) {
      await expect(page.getByRole("dialog", { name: "Hostname details for api.example.test" })).toBeVisible()
    } else {
      await expect(page.getByRole("complementary", { name: "api.example.test" })).toBeVisible()
    }
    await expect(page.getByText("API.Example.Test.", { exact: true })).toBeVisible()
    await page.keyboard.press("Escape")
    await expect(opener).toBeFocused()
    if (viewport.width < 768) await page.getByRole("button", { name: "Open navigation" }).click()
    await page.getByRole("link", { name: "HTTP Observations", exact: true }).click()
    await expect(page.getByRole("combobox", { name: "Assessment" })).toHaveValue(firstAssessment.assessment_id)
    const observations = page.getByRole("table", { name: "HTTP observations" })
    await expect(observations.getByRole("cell", { name: "503", exact: true })).toBeVisible()
    await expect(page.locator(".recharts-wrapper")).toBeVisible()
    await page.getByText("Date range", { exact: true }).click()
    await expect(page.getByLabel("From (UTC)")).toBeVisible()
    const dates = await page.locator(".date-range-fields").boundingBox()
    const tableBounds = await observations.boundingBox()
    expect(dates!.y + dates!.height).toBeLessThanOrEqual(tableBounds!.y)
    await expectCsvDownload(page, "http-observations", '"503","reachable"')
    await expectLayoutToFit(page, viewport.width)
    const observationOpener = page.getByRole("button", { name: "Details for api.example.test 503, observation 2" })
    await observationOpener.click()
    const drawer = viewport.width < 1280
      ? page.getByRole("dialog", { name: "Observation details for api.example.test" })
      : page.getByRole("complementary", { name: "api.example.test" })
    await expect(drawer.getByText("Reported reachable")).toBeVisible()
    await expect(drawer.getByText("Revision 2")).toBeVisible()
    await expectLayoutToFit(page, viewport.width)
    await page.keyboard.press("Escape")
    await expect(observationOpener).toBeFocused()
    if (viewport.width < 768) await page.getByRole("button", { name: "Open navigation" }).click()
    await page.getByRole("link", { name: "Audit", exact: true }).click()
    await expect(page.getByRole("combobox", { name: "Assessment" })).toHaveValue(firstAssessment.assessment_id)
    const auditTable = page.getByRole("table", { name: "Audit records" })
    await expect(auditTable.getByRole("cell", { name: "outside_parent_domain" })).toBeVisible()
    await expect(auditTable.getByRole("cell", { name: longReason })).toHaveCSS("overflow-wrap", "anywhere")
    await expectCsvDownload(page, "audit", '"hostname_import","false","outside_parent_domain"')
    await expectLayoutToFit(page, viewport.width)
    const auditOpener = auditTable.getByRole("button", { name: "Details for Hostname import, event 1" })
    await auditOpener.click()
    const auditDrawer = viewport.width < 1280
      ? page.getByRole("dialog", { name: "Audit event details for Hostname import" })
      : page.getByRole("complementary", { name: "Hostname import" })
    await expect(auditDrawer.getByText("Revision 2")).toBeVisible()
    await expect(auditDrawer.getByText("Not recorded")).toBeVisible()
    await expectLayoutToFit(page, viewport.width)
    await page.keyboard.press("Escape")
    await expect(auditOpener).toBeFocused()
    expect(outbound).toEqual([])
    expect(apiRequests.sort()).toEqual([...Object.keys(responses), `${base}/overview`].sort())
    expect(exports).toEqual([`${base}/hostnames`, `${base}/observations`, `${base}/audit`])
  })
}
