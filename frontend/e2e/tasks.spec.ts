import { expect, test } from '@playwright/test'
test.beforeEach(async ({ page, request }) => { expect((await request.post('/__test/reset')).ok()).toBe(true); await page.addInitScript(() => { localStorage.clear(); localStorage.setItem('nanoclaw-language', 'en') }) })
test('task preflight, create, pause, resume and human decision', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-chromium'); await page.goto('/workspace?view=trade')
  await expect(page.getByRole('heading', { name: 'Tasks and workflows' })).toBeVisible(); await page.getByRole('button', { name: /Seeded trade task/ }).click()
  await page.getByRole('button', { name: 'Pause' }).click(); await expect(page.getByText('paused', { exact: true }).first()).toBeVisible()
  await page.getByRole('button', { name: 'Resume' }).click(); await expect(page.getByText('running', { exact: true }).first()).toBeVisible()
  await page.getByRole('button', { name: 'Approve' }).click(); await page.locator('dialog[open] footer button.primary').click(); await expect(page.getByText('confirm_source')).not.toBeVisible()
  await page.getByRole('button', { name: 'New task' }).click(); await page.locator('dialog[open] textarea').first().fill('RFQ source'); await page.getByRole('button', { name: 'Run preflight' }).click(); await expect(page.getByText('Ready to start')).toBeVisible(); await page.locator('dialog[open] footer button.primary').click(); await expect(page.getByRole('heading', { name: 'full task' })).toBeVisible()
})
test('task mobile list and detail remain usable', async ({ page }, testInfo) => { test.skip(testInfo.project.name !== 'mobile-chromium'); await page.goto('/workspace?view=trade'); await page.getByRole('button', { name: /Seeded trade task/ }).click(); await expect(page.getByText('source_ingestion').first()).toBeVisible(); const rail = await page.locator('.rail').boundingBox(); const layout = await page.locator('.task-layout').boundingBox(); expect(layout!.y + layout!.height).toBeLessThanOrEqual(rail!.y + 1) })
