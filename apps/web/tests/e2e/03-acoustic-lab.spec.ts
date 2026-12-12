/**
 * E2E: Acoustic Laboratory
 * Tests file upload, signal analysis, and feature/prediction display.
 */
import { test, expect } from '@playwright/test'
import { goto, expectPageLoads, requireBackend, API_URL } from './helpers'
import path from 'path'
import fs from 'fs'

const WAV_PATH = path.resolve(__dirname, '../../../../test_upload.wav')

test('acoustic lab page renders', async ({ page }) => {
  await goto(page, '/acoustic-lab')
  await expectPageLoads(page)
})

test('acoustic lab shows upload area', async ({ page }) => {
  await goto(page, '/acoustic-lab')
  const body = await page.locator('body').textContent()
  // Should mention upload or waveform
  expect(/upload|wav|flac|acoustic|signal/i.test(body ?? '')).toBe(true)
})

test('backend upload endpoint accepts WAV', async ({ page }) => {
  const backendOk = await requireBackend(page)
  if (!backendOk || !fs.existsSync(WAV_PATH)) {
    test.skip()
    return
  }
  const wavBytes = fs.readFileSync(WAV_PATH)
  const r = await page.request.post(`${API_URL}/api/v1/signals/upload`, {
    multipart: {
      file: { name: 'test.wav', mimeType: 'audio/wav', buffer: wavBytes },
    },
  })
  expect(r.status()).toBe(200)
  const body = await r.json()
  expect(body.recording_id).toBeTruthy()
  expect(body.sampling_rate_hz).toBe(8000)

  // Follow-on: features should be available
  const rid = body.recording_id
  const feat = await page.request.get(`${API_URL}/api/v1/signals/${rid}/features`)
  expect(feat.status()).toBe(200)
  const featBody = await feat.json()
  expect(featBody.feature_count).toBe(78)
  expect(featBody.nan_count).toBe(0)
})

test('invalid file type is rejected by backend', async ({ page }) => {
  const backendOk = await requireBackend(page)
  if (!backendOk) {
    test.skip()
    return
  }
  const r = await page.request.post(`${API_URL}/api/v1/signals/upload`, {
    multipart: {
      file: {
        name: 'bad.txt',
        mimeType: 'text/plain',
        buffer: Buffer.from('this is not audio'),
      },
    },
  })
  expect(r.status()).toBe(415)
})
