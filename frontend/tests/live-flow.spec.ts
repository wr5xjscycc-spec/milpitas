import { test, expect } from '@playwright/test'

// Live end-to-end flow against the REAL seeded backend (127.0.0.1:8000). NO route mocks.
test.use({ viewport: { width: 1440, height: 900 } })

test('live lesson flow: hub seeded data -> concept -> lesson questions -> advance', async ({ page }) => {
  const consoleErrors: string[] = []
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()) })

  // ── 1. Domain Hub with real seeded data ────────────────────────────────────
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Choose a Domain' })).toBeVisible()

  // Top bar: real seeded streak / XP / user. Stats load async, so use web-first
  // retrying assertions (NOT a one-shot innerText read) to let the values settle.
  const topbar = page.locator('.topbar__right')
  await expect(topbar).toContainText('5-day streak', { timeout: 8000 })
  // XP badge should show the seeded value (>= 340; grows past 340 as grades land).
  await expect(async () => {
    const t = await topbar.innerText()
    const m = t.match(/(\d+)\s*XP/)
    expect(m, `XP not found in top bar: "${t}"`).not.toBeNull()
    expect(Number(m![1])).toBeGreaterThanOrEqual(340)
  }).toPass({ timeout: 8000 })

  // User name Mateo appears in the top bar.
  await expect(topbar).toContainText('Mateo')

  // Mathematics card: mastered + available concepts.
  await expect(page.getByText('Mathematics')).toBeVisible()
  // Mastered concept (button is not rendered for mastered; it's a label). Use text.
  await expect(page.getByText('Fractions — Numerator & Denominator')).toBeVisible()
  // The mastered label sits next to a "Mastered" state.
  await expect(page.getByText('Mastered').first()).toBeVisible()
  // Available concepts have a clickable button + Start.
  await expect(page.getByRole('button', { name: 'Equivalent Fractions' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Comparing Fractions' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Start' }).first()).toBeVisible()

  await page.screenshot({ path: 'screenshots/live-flow-hub.png', fullPage: true })

  // ── 2. Open ConceptDetail for "Equivalent Fractions" ────────────────────────
  await page.getByRole('button', { name: 'Equivalent Fractions' }).first().click()
  await expect(page.getByRole('heading', { name: 'About this concept' })).toBeVisible()

  // ── 3. Enter the lesson; real questions must load (not stuck/loading/error) ──
  await page.getByRole('button', { name: 'Resume' }).click()

  // The loading placeholder must disappear and a real question prompt appear.
  await expect(page.getByText('Loading questions...')).toHaveCount(0, { timeout: 10000 })
  await expect(page.getByText('No questions available for this lesson.')).toHaveCount(0)
  await expect(page.getByText('Could not load questions. Please try again.')).toHaveCount(0)

  // "Question 1 of 5" progress and a Check Answer button confirm a live question.
  await expect(page.getByText(/Question\s*1\s*of\s*5/)).toBeVisible({ timeout: 10000 })
  await expect(page.getByRole('button', { name: 'Check Answer' })).toBeVisible()
  // At least one answer option is rendered.
  await expect(page.locator('.option').first()).toBeVisible()

  await page.screenshot({ path: 'screenshots/live-flow-lesson.png', fullPage: true })

  // ── 4. Answer one MC question and advance to question 2 ─────────────────────
  await page.locator('.option').first().click()
  await page.getByRole('button', { name: 'Check Answer' }).click()
  // After checking, the button label flips to "Continue".
  await expect(page.getByRole('button', { name: 'Continue' })).toBeVisible()
  await page.getByRole('button', { name: 'Continue' }).click()

  // Should now be on question 2 of 5.
  await expect(page.getByText(/Question\s*2\s*of\s*5/)).toBeVisible({ timeout: 8000 })

  // No console errors during the flow.
  expect(consoleErrors, `console errors: ${consoleErrors.join('\n')}`).toEqual([])
})
