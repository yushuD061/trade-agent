import { expect, test } from '@playwright/test'
import { resolve } from 'node:path'

test.beforeEach(async ({ page, request }) => {
  expect((await request.post('/__test/reset')).ok()).toBe(true)
  await page.addInitScript(() => { localStorage.clear(); localStorage.setItem('nanoclaw-language', 'en') })
})

test('knowledge import, OCR review, classification, and delete', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-chromium')
  await page.goto('/workspace?view=knowledge')
  await expect(page.getByRole('heading', { name: 'Knowledge base' })).toBeVisible()
  await page.getByText('product-guide.pdf').click()
  await expect(page.getByText('SKU-100')).toBeVisible()
  await page.getByRole('button', { name: 'Approve review' }).click()
  await page.locator('.detail-drawer select').selectOption('public')
  await expect(page.locator('.detail-drawer select')).toHaveValue('public')
  await page.locator('input[type=file]').setInputFiles(resolve('e2e/fixtures/quote.md'))
  await expect(page.getByText('quote.md')).toBeVisible()
  await page.locator('.knowledge-card', { hasText: 'quote.md' }).getByRole('button', { name: 'Delete' }).click()
  await page.locator('dialog footer button.primary').click()
  await expect(page.getByText('quote.md')).not.toBeVisible()
})

test('knowledge mobile detail does not overlap bottom navigation', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile-chromium')
  await page.goto('/workspace?view=knowledge')
  await page.getByText('product-guide.pdf').click()
  const drawer = await page.locator('.detail-drawer').boundingBox()
  const rail = await page.locator('.rail').boundingBox()
  expect(drawer).not.toBeNull(); expect(rail).not.toBeNull()
  expect(drawer!.y + drawer!.height).toBeLessThanOrEqual(rail!.y + 1)
})
