import { expect, test } from '@playwright/test'

test.beforeEach(async ({ request }) => {
  expect((await request.post('/__test/reset')).ok()).toBe(true)
})

test('marketing landing and product routes are Vue pages', async ({ page }) => {
  await page.goto('/official')
  await expect(page.locator('[data-entry="marketing"]')).toBeVisible()
  await expect(page.getByRole('heading', { name: /采购、行业方案|procurement, industry|Beschaffung/ }).first()).toBeVisible()
  await page.locator('a[href="/product"]').first().click()
  await expect(page).toHaveURL(/\/product$/)
  await expect(page.locator('[data-entry="product"]')).toBeVisible()
  await expect(page.locator('.disabled-purchase')).toBeDisabled()
})

test('marketing language switch and procurement form are available', async ({ page }) => {
  await page.goto('/official')
  await page.getByRole('button', { name: 'EN' }).click()
  await expect(page.getByRole('heading', { name: /Put procurement, industry/ })).toBeVisible()
  await page.getByRole('link', { name: /Start a procurement conversation/ }).click()
  await expect(page.locator('#procurement')).toBeVisible()
  await expect(page.getByLabel('Work email')).toBeVisible()
})
