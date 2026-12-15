import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { realPath, settled, signIn } from './helpers'

// Every screen, with the demo data: no serious accessibility problems, nothing wider than the
// window, and every button and tab big enough to tap.

const CUSTOMER = 'ayesha.demo@example.com'
const WORKER = 'bilal.demo@example.com'

const SCREENS: { name: string; path: string; as?: string; resolve?: string }[] = [
  { name: 'login', path: '/login' },
  { name: 'register', path: '/register' },
  { name: 'my jobs', path: '/jobs', as: CUSTOMER },
  { name: 'post a job', path: '/jobs/new', as: CUSTOMER },
  { name: 'job with bids', path: '/jobs/:id', as: CUSTOMER, resolve: 'Kitchen tap leaking' },
  { name: 'find workers', path: '/workers', as: CUSTOMER },
  { name: 'worker profile', path: '/workers/:me', as: WORKER },
  { name: 'bookings', path: '/bookings', as: CUSTOMER },
  { name: 'booking to review', path: '/bookings/:id', as: CUSTOMER, resolve: 'Wardrobe door repair' },
  { name: 'booking to confirm', path: '/bookings/:id', as: CUSTOMER, resolve: 'Replace a hall light' },
  { name: 'booking waiting for the customer', path: '/bookings/:id', as: 'tariq.demo@example.com', resolve: 'Replace a hall light' },
  { name: 'notifications', path: '/notifications', as: CUSTOMER },
  { name: 'account', path: '/account', as: CUSTOMER },
  { name: 'help', path: '/help', as: CUSTOMER },
  { name: 'new support request', path: '/help/new', as: CUSTOMER },
  { name: 'support request', path: '/help/requests/:id', as: CUSTOMER, resolve: 'Change my phone number' },
  { name: 'job feed', path: '/feed', as: WORKER },
  { name: 'bid form', path: '/jobs/:id', as: WORKER, resolve: 'Geyser needs checking' },
  { name: 'my bids', path: '/bids', as: WORKER },
  { name: 'saved jobs', path: '/saved', as: 'waseem.demo@example.com' },
  { name: 'own profile', path: '/profile', as: WORKER },
  { name: 'bookings as a worker', path: '/bookings', as: WORKER },
  { name: 'booking to start', path: '/bookings/:id', as: 'tariq.demo@example.com', resolve: 'AC service before summer' },
  { name: 'booking to finish', path: '/bookings/:id', as: 'fahad.demo@example.com', resolve: 'Fridge not cooling' },
]

for (const s of SCREENS) {
  test(`REQ-UI-1 REQ-UI-3 REQ-UI-4 ${s.name}: fits the width, 44 px targets, no serious axe violations`, async ({ page, request }) => {
    let path = s.path
    if (s.as) path = await realPath(request, await signIn(page, request, s.as), s.path, s.resolve)
    await page.goto(path)
    await settled(page)
    expect(new URL(page.url()).pathname).toBe(path)

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    expect(overflow, 'horizontal overflow in px').toBeLessThanOrEqual(0)

    // Two languages make long labels: none may be cut off or run outside its button or tab.
    const clipped = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>('main a, main button, nav a')]
        .filter((el) => el.offsetParent && el.scrollWidth > el.clientWidth + 1)
        .map((el) => el.innerText),
    )
    expect(clipped, 'labels wider than their button').toEqual([])

    // Links inside a sentence are exempt; buttons, tabs, chips and button-like links are not.
    const small = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>('button, header a, nav a, a.rounded-full, input, select, textarea')]
        .filter((el) => el.offsetParent && !el.closest('.sr-only'))
        .map((el) => el.closest('label') ?? el) // the whole label is the target
        .map((el) => ({ what: el.getAttribute('aria-label') ?? el.innerText, box: el.getBoundingClientRect() }))
        .filter(({ box }) => box.height < 43.5 || box.width < 43.5)
        .map(({ what, box }) => `${what}: ${Math.round(box.width)} x ${Math.round(box.height)}`),
    )
    expect(small, 'targets under 44 px').toEqual([])
    const baseSize = await page.evaluate(() => getComputedStyle(document.documentElement).fontSize)
    expect(baseSize).toBe('16px')

    const { violations } = await new AxeBuilder({ page }).analyze()
    const bad = violations
      .filter((v) => v.impact === 'serious' || v.impact === 'critical')
      .map((v) => ({ rule: v.id, where: v.nodes.map((x) => x.target.join(' ')) }))
    expect(bad).toEqual([])
  })
}
