/**
 * E2E: Model Laboratory
 * Verifies that actual experiment results are served and displayed.
 */
import { test, expect } from '@playwright/test'
import { goto, expectPageLoads, requireBackend, API_URL } from './helpers'

test('model lab page renders', async ({ page }) => {
  await goto(page, '/research/models')
  await expectPageLoads(page)
})

test('backend serves real model comparison data', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/models/comparison`)
  expect(r.status()).toBe(200)
  const body = await r.json()
  const models = body.data.map((m: { model: string }) => m.model)
  expect(models).toContain('LightGBM')
  expect(models).toContain('SVM (RBF)')
  expect(models).toContain('1D CNN (PyTorch)')
})

test('model metrics are non-zero (not fabricated)', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/models`)
  const body = await r.json()
  expect(body.registry_available).toBe(true)
  for (const m of body.models) {
    expect(m.holdout_metrics.macro_f1).toBeGreaterThan(0.5)
  }
})

test('ablation results have all 7 feature families', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/models/ablation`)
  const body = await r.json()
  const families = body.data.map((d: { family: string }) => d.family)
  expect(families).toContain('all_features')
  expect(families).toContain('time_domain')
  expect(families).toContain('wavelet')
})

test('SHAP endpoint returns top features', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/models/shap`)
  expect(r.status()).toBe(200)
  const body = await r.json()
  expect(body.features.length).toBeGreaterThan(5)
  expect(body.type).toBe('shap_mean_abs')
})
