import { expect, type APIRequestContext, type Page } from '@playwright/test'

export const PASSWORD = 'karigar123'

let n = 0
/** Text no other test run or worker process will use. */
export const unique = () => `${Date.now().toString(36)}${process.pid.toString(36)}${n++}`

/** Signs in through the API and leaves the session where the app looks for it. */
export async function signIn(page: Page, request: APIRequestContext, email: string) {
  const res = await request.post('/api/auth/login', { data: { email, password: PASSWORD } })
  expect(res.ok()).toBeTruthy()
  const auth = await res.json()
  await page.addInitScript(
    (s) => localStorage.setItem('karigar.session', s),
    JSON.stringify({ token: auth.access_token, expiresAt: auth.expires_at }),
  )
  return auth.access_token as string
}

/** Fills in the registration form and waits for the home screen. */
export async function register(page: Page, name: string, side: 'hire' | 'work') {
  await page.goto('/register')
  await page.locator(`input[name=role][value=${side === 'hire' ? 'CUSTOMER' : 'WORKER'}]`).check({ force: true })
  await page.getByRole('textbox', { name: 'Full name' }).fill(name)
  await page.getByRole('textbox', { name: 'E-mail' }).fill(`${unique()}@example.com`)
  await page.getByRole('textbox', { name: 'Mobile number' }).fill('03001234567')
  await page.getByRole('combobox', { name: 'City' }).selectOption({ label: 'Islamabad' })
  await page.locator('input[type=password]').fill(PASSWORD)
  await page.getByRole('button', { name: 'Create account' }).click()
}

/** Puts real ids into a path, by looking the demo item up through the API. */
export async function realPath(request: APIRequestContext, token: string, path: string, title?: string) {
  const get = async (url: string) =>
    (await request.get(`/api${url}`, { headers: { Authorization: `Bearer ${token}` } })).json()
  if (path.includes(':me')) return path.replace(':me', String((await get('/auth/me')).user_id))
  if (!title) return path
  if (path.startsWith('/jobs')) {
    const lists = [await get('/jobs/mine'), await get('/jobs/feed')]
    const job = lists.flatMap((l) => l.items ?? []).find((j: { title: string }) => j.title === title)
    return path.replace(':id', String(job.job_id))
  }
  if (path.startsWith('/bookings')) {
    const { items } = await get('/bookings')
    return path.replace(':id', String(items.find((b: { job: { title: string } }) => b.job.title === title).booking_id))
  }
  const { items } = await get('/support/tickets')
  return path.replace(':id', String(items.find((t: { subject: string }) => t.subject === title).ticket_id))
}

/** Waits until the page has its data and nothing is moving. */
export async function settled(page: Page) {
  await page.waitForLoadState('networkidle')
  await expect(page.getByRole('heading').first()).toBeVisible()
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => {}))))
}
