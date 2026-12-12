/**
 * E2E: Navigation — every workspace route renders without crashing.
 * Tests run against the live dev server (npm run dev on :3000).
 */
import { test, expect } from '@playwright/test'
import { goto, expectPageLoads } from './helpers'

const ROUTES = [
  { path: '/',                              name: 'root redirect'           },
  { path: '/overview',                      name: 'overview'                },
  { path: '/acoustic-lab',                  name: 'acoustic lab'            },
  { path: '/devices',                       name: 'devices'                 },
  { path: '/incidents',                     name: 'incidents'               },
  { path: '/pipeline-network',              name: 'pipeline network'        },
  { path: '/research/models',               name: 'model laboratory'        },
  { path: '/research/datasets',             name: 'dataset studio'          },
  { path: '/system/health',                 name: 'system health'           },
]

for (const route of ROUTES) {
  test(`page loads: ${route.name}`, async ({ page }) => {
    await goto(page, route.path)
    await expectPageLoads(page)
    // No JS error overlay
    await expect(page.locator('[data-nextjs-dialog-header]')).not.toBeVisible()
  })
}

test('navigation sidebar is present on workspace pages', async ({ page }) => {
  await goto(page, '/overview')
  // Sidebar should be rendered (nav element or sidebar landmark)
  const sidebar = page.locator('nav, aside').first()
  await expect(sidebar).toBeVisible()
})

test('mode indicator is visible', async ({ page }) => {
  await goto(page, '/overview')
  // DataSourceIndicator shows the current mode
  const modeText = page.getByText(/demo|replay|live/i).first()
  await expect(modeText).toBeVisible()
})
