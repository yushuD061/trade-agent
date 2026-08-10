import { expect, test } from '@playwright/test'

test.beforeEach(async ({ page, request }) => { expect((await request.post('/__test/reset')).ok()).toBe(true); await page.addInitScript(() => localStorage.clear()) })

test('customer registers, restores a session, sends a WebSocket inquiry and controls task', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop-chromium')
  await page.goto('/customer')
  await page.getByRole('button', { name: 'Sign in / Register' }).click()
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByPlaceholder('Email').fill('buyer@example.test')
  await page.getByPlaceholder('Password').first().fill('correct horse battery')
  await page.getByPlaceholder('Confirm password').fill('correct horse battery')
  await page.locator('dialog[open] footer button.primary').click()
  await expect(page.getByRole('heading', { name: 'New customer inquiry' })).toBeVisible()
  await page.getByPlaceholder('Tell us what you need').fill('Need 500 public widgets')
  await page.getByRole('button', { name: 'Send inquiry' }).click()
  await expect(page.getByText('Customer reply: Need 500 public widgets')).toBeVisible()
  await expect(page.getByText('Inquiry progress')).toBeVisible()
  await page.getByRole('button', { name: 'Pause' }).click()
  await expect(page.getByText('paused')).toBeVisible()
  await page.getByRole('button', { name: 'Contact us' }).click()
  await expect(page.getByRole('link', { name: 'sales@example.test' })).toBeVisible()
})

test('customer rates page loads, swaps currencies and keeps legacy card layout', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop-chromium')
  await page.goto('/customer')
  await page.route('https://open.er-api.com/v6/latest/USD', async route => route.fulfill({ contentType: 'application/json', body: JSON.stringify({ rates: { USD: 1, EUR: 0.9, CNY: 7.2 } }) }))
  await page.getByRole('button', { name: 'Reference rates' }).click()
  await expect(page.locator('.customer-converter-card')).toBeVisible()
  await page.locator('.customer-converter-card select').first().selectOption('EUR')
  await page.getByRole('button', { name: 'Refresh' }).click()
  await expect(page.locator('.customer-rate-result')).toContainText('EUR')
  await page.getByRole('button', { name: 'Swap currencies' }).click()
  await expect(page.locator('.customer-currency-row select').first()).toHaveValue('CNY')
})

test('customer mobile layout keeps composer above bottom navigation', async ({ page }, info) => {
  test.skip(info.project.name !== 'mobile-chromium')
  await page.goto('/customer')
  const composer = await page.locator('.customer-composer').boundingBox(), rail = await page.locator('.customer-rail').boundingBox()
  expect(composer!.y + composer!.height).toBeLessThanOrEqual(rail!.y + 1)
})
