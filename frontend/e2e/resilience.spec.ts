import { expect, test } from '@playwright/test'
import { register, signIn } from './helpers'

const CUSTOMER = 'ayesha.demo@example.com'

test('NFR-PERF-3 a slow request shows the waking-up banner until it finishes', async ({ page, request }) => {
  await signIn(page, request, CUSTOMER)
  let release = () => {}
  const held = new Promise<void>((r) => (release = r))
  await page.route('**/api/jobs/mine*', async (route) => {
    await held
    await route.continue()
  })
  await page.goto('/jobs')
  const banner = page.getByText('Waking up the server')
  await expect(page.getByRole('heading', { name: 'My jobs' })).toBeVisible()
  await expect(banner).toHaveCount(0)
  await expect(banner).toBeVisible({ timeout: 6000 })
  release()
  await expect(page.getByRole('link', { name: 'Kitchen tap leaking' })).toBeVisible()
  await expect(banner).toHaveCount(0)
})

test('NFR-REL-3 a crash shows a message with a way out, not a blank page', async ({ page, request }) => {
  await signIn(page, request, CUSTOMER)
  // A job without its category makes the list throw while drawing.
  await page.route('**/api/jobs/mine*', (route) =>
    route.fulfill({ json: { items: [{ job_id: 1 }], page: 1, size: 20, has_more: false } }),
  )
  await page.goto('/jobs')
  await expect(page.getByRole('heading', { name: 'This page stopped working' })).toBeVisible()
  await page.unroute('**/api/jobs/mine*')
  await page.getByRole('button', { name: 'Reload' }).click()
  await expect(page.getByRole('heading', { name: 'My jobs' })).toBeVisible()
})

test('REQ-UI-9 a failed load explains itself and can be retried', async ({ page, request }) => {
  await signIn(page, request, CUSTOMER)
  await page.route('**/api/jobs/mine*', (route) => route.abort())
  await page.goto('/jobs')
  await expect(page.getByText('Could not reach Karigar')).toBeVisible()
  await page.unroute('**/api/jobs/mine*')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('link', { name: 'Kitchen tap leaking' })).toBeVisible()
})

test('REQ-UI-5 a refused form keeps what was typed and marks the field', async ({ page, request }) => {
  await signIn(page, request, CUSTOMER)
  await page.goto('/jobs/new')
  const details = page.getByRole('textbox', { name: 'Details' })
  await details.fill('A long enough description of the work.')
  await page.getByRole('button', { name: 'Post job' }).click()
  await expect(page.getByRole('textbox', { name: 'Title' })).toHaveAttribute('aria-invalid', 'true')
  await expect(details).toHaveValue('A long enough description of the work.')
})

test('REQ-AUTH-9 worker screens send an account without worker mode to its account page', async ({ page, request }) => {
  await signIn(page, request, CUSTOMER)
  await page.goto('/feed')
  await expect(page).toHaveURL(/\/account$/)
})

test('REQ-AUTH-11 logging out ends the session on this device', async ({ page }) => {
  await register(page, 'Sana Iqbal', 'hire')
  await page.getByRole('link', { name: 'Account' }).click()
  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await page.goto('/jobs')
  await expect(page).toHaveURL(/\/login$/)
})
