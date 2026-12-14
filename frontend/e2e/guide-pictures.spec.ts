import { expect, test } from '@playwright/test'
import { realPath, settled, signIn } from './helpers'

// Retakes the pictures in docs/images for the quick-start guides, from the demo data. Run it
// after changing a label or a screen (playwright.config.ts leaves it out otherwise):
//
//   GUIDE_PICTURES=1 npx playwright test guide-pictures --project=phone

const CUSTOMER = 'ayesha.demo@example.com'
const WORKER = 'bilal.demo@example.com'

const PICTURES: { file: string; as?: string; path: string; resolve?: string; show?: string }[] = [
  { file: 'register', path: '/register', show: 'How will you use Karigar?' },
  { file: 'customer-post-job', as: CUSTOMER, path: '/jobs/new' },
  { file: 'customer-bids', as: CUSTOMER, path: '/jobs/:id', resolve: 'Kitchen tap leaking', show: 'Bids (' },
  { file: 'customer-review', as: CUSTOMER, path: '/bookings/:id', resolve: 'Wardrobe door repair', show: 'Your review' },
  { file: 'worker-profile', as: WORKER, path: '/profile' },
  { file: 'worker-feed', as: WORKER, path: '/feed' },
  { file: 'worker-bid', as: WORKER, path: '/jobs/:id', resolve: 'Geyser needs checking', show: 'Your price' },
  { file: 'worker-booking', as: 'tariq.demo@example.com', path: '/bookings/:id', resolve: 'AC service before summer' },
  { file: 'worker-bids', as: WORKER, path: '/bids' },
]

for (const p of PICTURES) {
  test(p.file, async ({ page, request }) => {
    const path = p.as ? await realPath(request, await signIn(page, request, p.as), p.path, p.resolve) : p.path
    await page.goto(path)
    await settled(page)
    if (p.show) {
      const at = page.getByText(p.show).first()
      await expect(at).toBeVisible()
      // Leave the fixed header clear of it.
      await at.evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 90))
    }
    await page.screenshot({ path: `../docs/images/${p.file}.png` })
  })
}
