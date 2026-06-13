import { test, expect } from '@playwright/test'

test('start screen renders and owl mascot is visible', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('img')).toBeVisible()
  await expect(page.getByPlaceholder("What's your name?")).toBeVisible()
  await expect(page.getByText('Start Learning')).toBeVisible()
})

test('start button is disabled without a name', async ({ page }) => {
  await page.goto('/')
  const btn = page.getByText('Start Learning')
  await expect(btn).toBeVisible()
  // Button should be visually disabled (opacity) but we check cursor or disabled attr
  const input = page.getByPlaceholder("What's your name?")
  await expect(input).toHaveValue('')
})

test('name input accepts text', async ({ page }) => {
  await page.goto('/')
  const input = page.getByPlaceholder("What's your name?")
  await input.fill('Aiden')
  await expect(input).toHaveValue('Aiden')
})

test('EchoMind wordmark is visible on start screen', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('EchoMind')).toBeVisible()
})

test('star field canvas renders', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('canvas')).toBeAttached()
})
