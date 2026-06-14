import { test, expect } from '@playwright/test'

// No route mocks — hits the real seeded backend at 127.0.0.1:8000.
test.use({ viewport: { width: 1440, height: 900 } })

test('live hub shows seeded data', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Choose a Domain' })).toBeVisible()
  await page.waitForTimeout(1200)
  await page.screenshot({ path: 'screenshots/live-01-hub.png', fullPage: true })
})

test('live lesson loads real questions', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Choose a Domain' })).toBeVisible()
  await page.getByRole('button', { name: 'Equivalent Fractions' }).first().click()
  await expect(page.getByRole('heading', { name: 'About this concept' })).toBeVisible()
  await page.getByRole('button', { name: 'Resume' }).click()
  // Real question text appears (mock provider returns concept content).
  await page.waitForTimeout(1500)
  await page.screenshot({ path: 'screenshots/live-02-lesson.png', fullPage: true })
})
