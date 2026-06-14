import { test, expect, type Page } from '@playwright/test'

// Desktop website viewport (matches the wide mockups).
test.use({ viewport: { width: 1440, height: 900 } })

const MASTERY = {
  child_id: 'child_mateo',
  // Only first concepts mastered -> reproduces the mockup's mastered/available/locked pattern.
  mastery: { fractions_equivalence: 'mastered', main_idea_and_details: 'mastered' } as Record<string, string>,
}

const STATS = {
  child_id: 'child_mateo',
  streak_days: 5,
  total_xp: 340,
  level_name: 'Scholar',
  xp_to_next: 60,
}

const MIXED_QUESTIONS = {
  concept_id: 'decimal_place_value',
  questions: [
    {
      type: 'multiple_choice',
      prompt: 'Which fraction is equivalent to 1/2?',
      options: ['2/6', '2/4', '3/5', '4/9'],
      correct_index: 1,
      hint: 'Think: if you double both the numerator and denominator, the value stays the same.',
      explanation: '2/4 simplifies to 1/2.',
    },
    {
      type: 'fill_blank',
      prompt: 'The bottom number in a fraction is called the ___',
      options: ['denominator', 'numerator', 'quotient', 'divisor'],
      correct_index: 0,
      hint: 'It lives downstairs, under the line.',
      explanation: 'The denominator is the bottom number of a fraction.',
    },
    {
      type: 'true_false',
      prompt: '3/4 is greater than 1/2.',
      options: ['True', 'False'],
      correct_index: 0,
      explanation: '3/4 equals 0.75, which is greater than 0.5.',
    },
    {
      type: 'order_sequence',
      prompt: 'Tap in the correct order:',
      options: ['seed', 'plant', 'big tree'],
      correct_order: [0, 1, 2],
      explanation: 'A seed grows into a plant, then a big tree.',
    },
    {
      type: 'multiple_choice',
      prompt: 'Which is the larger fraction?',
      options: ['1/4', '1/2', '1/8', '1/3'],
      correct_index: 1,
      hint: 'Bigger pieces come from fewer cuts.',
      explanation: '1/2 is the largest of these fractions.',
    },
  ],
}

const ALL_MC = {
  concept_id: 'decimal_place_value',
  questions: Array.from({ length: 4 }, (_, i) => ({
    type: 'multiple_choice',
    prompt: `Which fraction is equivalent to 1/2? (${i + 1})`,
    options: ['2/6', '2/4', '3/5', '4/9'],
    correct_index: 1,
    hint: 'Double both numbers and the value stays the same.',
    explanation: '2/4 simplifies to 1/2.',
  })),
}

async function mockBackend(page: Page, questions: object = MIXED_QUESTIONS) {
  const json = (body: object) => ({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })
  await page.route('**/sessions', (r) => r.fulfill(json({ session_id: 'sess_demo' })))
  await page.route('**/children/*/mastery', (r) => r.fulfill(json(MASTERY)))
  await page.route('**/children/*/stats', (r) => r.fulfill(json(STATS)))
  await page.route('**/children/*/game-state', (r) => r.fulfill(json({ total_stars: 12, session_stars: 3, active_powerups: [] })))
  await page.route('**/children/*/level', (r) => r.fulfill(json({ level_name: 'Scholar', stars_in_level: 3, stars_to_next: 5 })))
  await page.route('**/sessions/*/questions', (r) => r.fulfill(json(questions)))
  await page.route('**/sessions/*/grade', (r) => r.fulfill(json({ ok: true })))
  await page.route('**/sessions/*/end', (r) => r.fulfill(json({ ok: true })))
  await page.route('**/sessions/*/summary', (r) =>
    r.fulfill(
      json({
        session_id: 'sess_demo',
        teacher_summary: {
          text: 'Mateo demonstrated solid understanding of equivalent fractions, correctly identifying 4 of 5 models. He slowed on comparing unlike denominators; the hint intervention fired once and he recovered within 12 seconds.',
          elof_mappings: {
            'Common Core Math — Fractions (4.NF)': 'Progressing',
            'Common Core ELA — Informational Text (RI.4)': 'On track',
          },
          generated_at: '2026-06-13T18:00:00Z',
        },
        parent_update: { text: 'Mateo had a strong fractions session today.', generated_at: '2026-06-13T18:00:00Z' },
      })
    )
  )
}

test('domain hub', async ({ page }) => {
  await mockBackend(page)
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Choose a Domain' })).toBeVisible()
  await expect(page.getByText('Mathematics')).toBeVisible()
  await page.waitForTimeout(400)
  await page.screenshot({ path: 'screenshots/01-domain-hub.png', fullPage: true })
})

test('clicking the EchoMind logo returns home', async ({ page }) => {
  await mockBackend(page)
  await page.goto('/')
  await page.getByRole('button', { name: 'Equivalent Fractions' }).first().click()
  await expect(page.getByRole('heading', { name: 'About this concept' })).toBeVisible()
  // Click the brand → back to the hub.
  await page.getByRole('button', { name: 'EchoMind home' }).click()
  await expect(page.getByRole('heading', { name: 'Choose a Domain' })).toBeVisible()
})

test('concept detail', async ({ page }) => {
  await mockBackend(page)
  await page.goto('/')
  await expect(page.getByText('Equivalent Fractions')).toBeVisible()
  // Open the available concept.
  await page.getByRole('button', { name: 'Equivalent Fractions' }).first().click()
  await expect(page.getByRole('heading', { name: 'About this concept' })).toBeVisible()
  await page.waitForTimeout(300)
  await page.screenshot({ path: 'screenshots/02-concept-detail.png', fullPage: true })
})

test('lesson — multiple choice', async ({ page }) => {
  await mockBackend(page)
  await page.goto('/')
  await page.getByRole('button', { name: 'Equivalent Fractions' }).first().click()
  await expect(page.getByRole('heading', { name: 'About this concept' })).toBeVisible()
  // Enter the lesson via the Resume button.
  await page.getByRole('button', { name: 'Resume' }).click()
  await expect(page.getByText('Which fraction is equivalent to 1/2?')).toBeVisible()
  await page.waitForTimeout(300)
  await page.screenshot({ path: 'screenshots/03-lesson-mc.png', fullPage: true })
})

test('lesson — fill in the blank type', async ({ page }) => {
  await mockBackend(page)
  await page.goto('/')
  await page.getByRole('button', { name: 'Equivalent Fractions' }).first().click()
  await page.getByRole('button', { name: 'Resume' }).click()
  await expect(page.getByText('Which fraction is equivalent to 1/2?')).toBeVisible()
  // Answer Q1 and continue to the fill-in-the-blank question.
  await page.locator('.option').first().click()
  await page.getByRole('button', { name: /Check Answer/ }).click()
  await page.getByRole('button', { name: /Continue/ }).click()
  await expect(page.getByText(/bottom number in a fraction/)).toBeVisible()
  await page.waitForTimeout(300)
  await page.screenshot({ path: 'screenshots/04-lesson-fill.png', fullPage: true })
})

test('lesson complete', async ({ page }) => {
  await mockBackend(page, ALL_MC)
  await page.goto('/')
  await page.getByRole('button', { name: 'Equivalent Fractions' }).first().click()
  await page.getByRole('button', { name: 'Resume' }).click()
  // Answer all 4 multiple-choice questions.
  for (let i = 0; i < 4; i++) {
    await page.locator('.option').first().waitFor()
    await page.locator('.option').nth(1).click() // the correct option (2/4)
    await page.getByRole('button', { name: /Check Answer/ }).click()
    await page.getByRole('button', { name: /Continue/ }).click()
  }
  await expect(page.getByRole('heading', { name: 'Lesson Complete' })).toBeVisible()
  await page.waitForTimeout(300)
  await page.screenshot({ path: 'screenshots/05-lesson-complete.png', fullPage: true })
})
