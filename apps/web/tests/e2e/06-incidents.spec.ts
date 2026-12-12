/**
 * E2E: Incident Management
 */
import { test, expect } from '@playwright/test'
import { goto, expectPageLoads, requireBackend, API_URL } from './helpers'

test('incidents page renders', async ({ page }) => {
  await goto(page, '/incidents')
  await expectPageLoads(page)
})

test('incidents list API returns structured data', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/incidents`)
  expect(r.status()).toBe(200)
  const body = await r.json()
  expect(Array.isArray(body.items)).toBe(true)
  expect(typeof body.total).toBe('number')
})

test('incident creation requires authentication', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  // No auth header → 401
  const r = await page.request.post(`${API_URL}/api/v1/incidents`, {
    data: {
      organization_id: 'test',
      title: 'Test incident',
      category: 'suspected_leakage',
    },
  })
  expect(r.status()).toBe(401)
})
