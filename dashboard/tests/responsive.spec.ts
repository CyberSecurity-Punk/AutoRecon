import { expect, test } from "@playwright/test"
import type { Page } from "@playwright/test"
import { assessmentPage, firstAssessment, overviewFixture } from "../src/test/apiFixtures"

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

for (const viewport of [{ width: 1440, height: 900 }, { width: 920, height: 900 }, { width: 390, height: 844 }]) {
  test(`dashboard stays local and fits a ${viewport.width}px viewport`, async ({ page }, testInfo) => {
    await page.setViewportSize(viewport)
    const outbound: string[] = []
    const apiRequests: string[] = []
    await page.route("**/*", async (route) => {
      const url = new URL(route.request().url())
      if (url.origin === "http://127.0.0.1:4173") await route.continue()
      else if (url.origin === "http://127.0.0.1:8765" && route.request().method() === "GET" &&
        ["/api/assessments", `/api/assessments/${firstAssessment.assessment_id}/overview`].includes(url.pathname)) {
        apiRequests.push(url.pathname)
        await route.fulfill({
          headers: { "Access-Control-Allow-Origin": "http://127.0.0.1:4173" },
          json: url.pathname === "/api/assessments" ? assessmentPage() : overviewFixture(),
        })
      }
      else { outbound.push(url.origin); await route.abort() }
    })
    await page.goto("/")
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
    await expectLayoutToFit(page, viewport.width)
    const opener = page.getByRole("button", { name: "Details for api.example.test" })
    await opener.focus()
    await page.keyboard.press("Enter")
    if (viewport.width < 1280) {
      await expect(page.getByRole("dialog", { name: "Hostname details for api.example.test" })).toBeVisible()
    } else {
      await expect(page.getByRole("complementary", { name: "api.example.test" })).toBeVisible()
    }
    await page.keyboard.press("Escape")
    await expect(opener).toBeFocused()
    for (const [path, title] of [["/observations", "HTTP Observations"], ["/audit", "Audit"]]) {
      await page.goto(path)
      await expect(page.getByRole("heading", { name: title, level: 1 })).toBeVisible()
      await expectLayoutToFit(page, viewport.width)
    }
    expect(outbound).toEqual([])
    expect(apiRequests).toEqual(["/api/assessments", `/api/assessments/${firstAssessment.assessment_id}/overview`])
  })
}
