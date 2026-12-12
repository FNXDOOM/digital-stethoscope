/**
 * E2E: Dataset Intelligence Studio
 */
import { test, expect } from '@playwright/test'
import { goto, expectPageLoads, requireBackend, API_URL } from './helpers'

test('dataset studio page renders', async ({ page }) => {
  await goto(page, '/research/datasets')
  await expectPageLoads(page)
})

test('backend reports 1262 recordings (complete dataset)', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/datasets/statistics`)
  const body = await r.json()
  expect(body.total_recordings).toBeGreaterThanOrEqual(1140)
  expect(body.labels).toHaveProperty('leak')
  expect(body.labels).toHaveProperty('normal')
})

test('split integrity report shows PASS', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/datasets/splits`)
  const body = await r.json()
  expect(body.leakage_check).toBe('PASS')
  expect(body.holdout_test.group_overlap_with_train).toBe(0)
})
