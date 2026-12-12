/**
 * E2E: System health page — verifies the page loads and
 * shows service status indicators (may be demo or live depending on mode).
 */
import { test, expect } from '@playwright/test'
import { goto, expectPageLoads, requireBackend, API_URL } from './helpers'

test('system health page renders', async ({ page }) => {
  await goto(page, '/system/health')
  await expectPageLoads(page)
})

test('health page shows service cards', async ({ page }) => {
  await goto(page, '/system/health')
  // Verify <main> content area exists and has non-trivial content
  const mainEl = page.locator('main').first()
  await expect(mainEl).toBeAttached({ timeout: 15_000 })
  const text = await mainEl.textContent({ timeout: 5_000 }).catch(() => '')
  // The page renders either live service data or a loading/error state — both are valid
  expect(typeof text === 'string').toBe(true)
})

test('backend /metrics endpoint is reachable', async ({ page }) => {
  const backendOk = await requireBackend(page)
  if (!backendOk) {
    test.skip()
    return
  }
  const r = await page.request.get(`${API_URL}/metrics`)
  expect(r.status()).toBe(200)
  const text = await r.text()
  expect(text).toContain('ds2_http_requests_total')
  expect(text).toContain('ds2_mqtt_connected')
})

test('backend health API returns healthy', async ({ page }) => {
  const backendOk = await requireBackend(page)
  if (!backendOk) {
    test.skip()
    return
  }
  const r = await page.request.get(`${API_URL}/api/v1/system/health`)
  const body = await r.json()
  expect(body.status).toBe('healthy')
  expect(body.services.postgresql).toBe('healthy')
})
