/**
 * E2E: IoT / Dataset Replay
 * Verifies replay mode is clearly separated from physical-device mode.
 */
import { test, expect } from '@playwright/test'
import { goto, requireBackend, API_URL } from './helpers'

test('replay API starts and stops cleanly', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }

  // Start replay
  const start = await page.request.post(`${API_URL}/api/v1/mqtt/replay/start`, {
    data: { n_devices: 1, speed: 100.0, seed: 42, per_device_recordings: 1 },
  })
  expect(start.status()).toBe(200)
  const startBody = await start.json()
  expect(startBody.status).toBe('starting')
  expect(startBody.note).toContain('dataset_replay')

  // Wait briefly
  await page.waitForTimeout(5000)

  // Check status
  const status = await page.request.get(`${API_URL}/api/v1/mqtt/replay/status`)
  const statusBody = await status.json()
  expect(statusBody.running).toBe(true)

  // Stop replay
  const stop = await page.request.post(`${API_URL}/api/v1/mqtt/replay/stop`)
  expect(stop.status()).toBe(200)
  const stopBody = await stop.json()
  expect(stopBody.status).toBe('stopped')
  expect(typeof stopBody.stats.published).toBe('number')
})

test('replay cannot run twice simultaneously', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }

  // Start
  const r1 = await page.request.post(`${API_URL}/api/v1/mqtt/replay/start`, {
    data: { n_devices: 1, speed: 100.0, seed: 42, per_device_recordings: 1 },
  })
  if (r1.status() !== 200) { test.skip(); return }

  await page.waitForTimeout(1000)

  // Second start → 409 Conflict
  const r2 = await page.request.post(`${API_URL}/api/v1/mqtt/replay/start`, {
    data: { n_devices: 1, speed: 100.0, seed: 42, per_device_recordings: 1 },
  })
  expect(r2.status()).toBe(409)

  // Cleanup
  await page.request.post(`${API_URL}/api/v1/mqtt/replay/stop`)
})

test('MQTT health shows connected status', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/mqtt/health`)
  const body = await r.json()
  expect(typeof body.mqtt.connected).toBe('boolean')
  expect(body.queue_capacity).toBe(500)
})

test('topic schema lists all required topics', async ({ page }) => {
  const ok = await requireBackend(page)
  if (!ok) { test.skip(); return }
  const r = await page.request.get(`${API_URL}/api/v1/mqtt/topics`)
  const body = await r.json()
  const topicKeys = Object.keys(body.topics).join(' ')
  expect(topicKeys).toContain('telemetry')
  expect(topicKeys).toContain('acoustic')
  expect(topicKeys).toContain('heartbeat')
  expect(topicKeys).toContain('predictions')
})
