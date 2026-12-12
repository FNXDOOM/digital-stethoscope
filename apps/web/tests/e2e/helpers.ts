import { Page, expect } from '@playwright/test'

export const API_URL = process.env.PLAYWRIGHT_API_URL ?? 'http://127.0.0.1:8000'

/** Wait for the backend to be reachable. Skips the test if it isn't. */
export async function requireBackend(page: Page) {
  try {
    const r = await page.request.get(`${API_URL}/api/v1/system/health`, { timeout: 5000 })
    return r.ok()
  } catch {
    return false
  }
}

/** Navigate and wait for content to stabilise (no infinite loading). */
export async function goto(page: Page, path: string) {
  await page.goto(path)
  await page.waitForLoadState('networkidle', { timeout: 30_000 }).catch(() => {
    /* ignore timeout — SPA may stream */
  })
}

/** Check that a page renders its main heading and no unhandled error boundary. */
export async function expectPageLoads(page: Page, heading?: string) {
  await expect(page.locator('body')).not.toBeEmpty()
  // No red "Something went wrong" / Next.js error overlay
  await expect(page.getByText('Something went wrong')).not.toBeVisible()
  if (heading) {
    await expect(page.getByRole('heading', { name: heading, exact: false })).toBeVisible()
  }
}
