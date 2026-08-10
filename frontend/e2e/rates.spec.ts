import { expect, test } from '@playwright/test'

const rates = { USD: 1, CNY: 7.2, EUR: 0.92, GBP: 0.79, JPY: 149, CHF: 0.88, CAD: 1.36, AUD: 1.52, SGD: 1.34, HKD: 7.82, AED: 3.67, SAR: 3.75 }

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => { localStorage.clear(); localStorage.setItem('nanoclaw-language', 'en') })
  await page.route('https://open.er-api.com/v6/latest/*', async (route) => {
    const base = route.request().url().split('/').at(-1) ?? 'USD'
    const baseValue = rates[base as keyof typeof rates] ?? 1
    await route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify({ rates: Object.fromEntries(Object.entries(rates).map(([key, value]) => [key, value / baseValue])), time_last_update_unix: 1786233600 }),
    })
  })
})

test('country-centered currency conversion and swap', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-chromium')
  await page.goto('/workspace?view=rates')
  await expect(page.getByRole('heading', { name: 'Choose countries and price trade with clarity' })).toBeVisible()
  await expect(page.locator('.country-picker').first().getByRole('button')).toHaveCount(1)
  await expect(page.locator('.country-picker').first().getByRole('button', { name: /United States/ })).not.toBeVisible()
  await page.locator('.country-picker-toggle').first().click()
  await expect(page.locator('.country-picker-grid')).toHaveCSS('grid-template-columns', /px/)
  await expect(page.locator('.country-option-scroller').getByRole('button')).toHaveCount(12)
  await expect(page.locator('.country-picker').first()).toHaveCSS('grid-template-columns', /1fr|px/)
  await expect(page.locator('.country-option-scroller')).toHaveCSS('overflow-y', 'auto')
  const converterBefore = await page.locator('.conversion-result').boundingBox()
  await page.locator('.country-option-scroller').getByRole('button', { name: /United States/ }).click()
  await expect(page.locator('.country-option-scroller')).not.toBeVisible()
  const converterAfter = await page.locator('.conversion-result').boundingBox()
  expect(Math.abs(converterAfter!.y - converterBefore!.y)).toBeLessThan(1)
  await page.locator('.country-picker-toggle').last().click()
  await page.locator('.country-option-scroller').getByRole('button', { name: /Germany/ }).click()
  await page.getByLabel('Amount').fill('1250')
  await expect(page.locator('.conversion-result strong')).toContainText('1,150.00')
  await page.getByRole('button', { name: 'Swap countries' }).click()
  await expect(page.locator('.amount-field b')).toHaveText('EUR')
  await expect(page.locator('.market-section')).toBeVisible()
})

test('currency page remains inside mobile workspace viewport', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile-chromium')
  await page.goto('/workspace?view=rates')
  await expect(page.locator('.country-converter')).toBeVisible()
  const content = await page.locator('.rates-redesign').boundingBox()
  const rail = await page.locator('.rail').boundingBox()
  expect(content!.y + content!.height).toBeLessThanOrEqual(rail!.y + 1)
  await expect(page.locator('.country-picker-toggle')).toHaveCount(2)
  const fromBox = await page.locator('.country-picker-toggle').first().boundingBox()
  const toBox = await page.locator('.country-picker-toggle').last().boundingBox()
  expect(Math.abs(fromBox!.y - toBox!.y)).toBeLessThan(2)
  await expect(page.locator('.country-picker').first().getByRole('button', { name: /United States/ })).not.toBeVisible()
})
