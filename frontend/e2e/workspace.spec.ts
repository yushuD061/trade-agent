import { expect, test } from '@playwright/test'
import { resolve } from 'node:path'

test.beforeEach(async ({ page, request }) => {
  const reset = await request.post('/__test/reset')
  expect(reset.ok()).toBe(true)
  await page.addInitScript(() => {
    localStorage.clear()
    localStorage.setItem('nanoclaw-language', 'en')
    localStorage.setItem('nanoclaw-theme', 'light')
  })
})

test('workspace official website link navigates in the current window', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-chromium')
  await page.goto('/workspace-vue')
  await page.locator('.rail-link').click()
  await expect(page).toHaveURL(/\/official$/)
  await expect(page.locator('[data-entry="marketing"]')).toBeVisible()
})

test('desktop workspace chat flow', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-chromium')
  await page.goto('/workspace')
  await expect(page.getByRole('heading', { name: 'Playwright seeded conversation' })).toBeVisible()
  await expect(page.getByText('Connected')).toBeVisible()
  await expect(page.locator('.workflow-panel')).toContainText('search_product')

  await page.getByLabel('New conversation').click()
  await expect(page.locator('#chat-title')).toHaveText('New conversation')
  await page.locator('input[type="file"]').setInputFiles(resolve(process.cwd(), 'e2e/fixtures/quote.md'))
  await expect(page.locator('.file-chip')).toContainText('quote.md')
  await page.locator('textarea').fill('Prepare the safe quotation')
  await page.locator('textarea').press('Enter')
  await expect(page.locator('.message.assistant').last()).toContainText('Context received: quote.md')
  await expect(page.locator('.message.user').last()).toHaveText(/Prepare the safe quotation/)

  await page.getByLabel('Theme').click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.locator('.language-button').click()
  await page.getByRole('option', { name: /Deutsch/ }).click()
  await expect(page.locator('textarea')).toHaveAttribute('placeholder', 'Nachricht an NanoClaw…')

  await page.locator('.conversation-item.active').hover()
  await page.locator('.conversation-item.active .conversation-delete').click()
  await page.locator('dialog footer button.primary').click()
  await expect(page.getByRole('heading', { name: 'Playwright seeded conversation' })).toBeVisible()
  const toastCloseButtons = page.locator('.nc-toast button')
  while (await toastCloseButtons.count()) await toastCloseButtons.first().click()
  await expect(page).toHaveScreenshot('workspace-desktop.png', { animations: 'disabled', maxDiffPixelRatio: 0.002 })
})

test('mobile workspace chat flow', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile-chromium')
  await page.goto('/workspace')
  await expect(page.getByText('Connected')).toBeVisible()
  await page.getByLabel('Menu').click()
  await expect(page.locator('.conversation-panel')).toHaveClass(/open/)
  await page.locator('.conversation-item', { hasText: 'Playwright seeded conversation' }).click()
  await expect(page.locator('.conversation-panel')).not.toHaveClass(/open/)

  await page.locator('textarea').fill('Mobile hello')
  await page.locator('textarea').press('Enter')
  await expect(page.locator('.message.assistant').last()).toContainText('Echo: Mobile hello')

  const composer = await page.locator('.composer-area').boundingBox()
  const rail = await page.locator('.rail').boundingBox()
  const stage = await page.locator('.main-stage').boundingBox()
  expect(composer).not.toBeNull()
  expect(rail).not.toBeNull()
  expect(stage).not.toBeNull()
  expect(composer!.y + composer!.height).toBeLessThanOrEqual(rail!.y + 1)
  expect(stage!.y + stage!.height).toBeLessThanOrEqual(rail!.y + 1)
  await expect(page).toHaveScreenshot('workspace-mobile.png', { animations: 'disabled', maxDiffPixelRatio: 0.002 })
})
