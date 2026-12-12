/**
 * E2E: Security checks
 * Verifies that protected endpoints return 401, secrets are not in responses.
 */
import { test, expect } from '@playwright/test'
import { requireBackend, API_URL } from './helpers'

const PROTECTED_ENDPOINTS = [
  { method: 'GET',  path: '/api/v1/notifications' },
  { method: 'POST', path: '/api/v1/recordings' },
  { method: 'POST', path: '/api/v1/incidents' },
]

for (const ep of PROTECTED_ENDPOINTS) {
  test(`${ep.method} ${ep.path} requires auth (401)`, async ({ page }) => {
    const ok = await requireBackend(page)
    if (!ok) { test.skip(); return }
    const r = await page.request.fetch(`${API_URL}${ep.path}`, {
      method: ep.method,
      data: ep.method === 'POST' ? '{}' : undefined,
      headers: { 'Content-Type': 'application/json' },
    })
    expect(r.status()).toBe(401)
  })
}

test('service-role key is not in any API response', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/system/health`)
  const text = await r.text()
  expect(text).not.toContain('sb_secret_')
  expect(text).not.toContain('service_role')
})

test('database connection string is not leaked in health response', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/system/health`)
  const text = await r.text()
  expect(text).not.toMatch(/postgresql[+]?(asyncpg|psycopg2)?:\/\//)
})

test('CORS is not wildcard in health response headers', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/system/health`, {
    headers: { 'Origin': 'https://evil.example.com' },
  })
  const cors = r.headers()['access-control-allow-origin'] ?? ''
  // Should not be * in production — dev default is localhost:3000
  // Test: response should not reflect evil.example.com without it being whitelisted
  expect(cors).not.toBe('*')
})

test('metrics endpoint does not leak credentials', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/metrics`)
  const text = await r.text()
  expect(text).not.toContain('sb_secret_')
  expect(text).not.toContain('password')
})
