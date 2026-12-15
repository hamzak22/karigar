import { expect, test } from '@playwright/test'
import { register, unique } from './helpers'

test('REQ-AUTH-10 REQ-BOOK-6 BR-10 NFR-SAF-3 golden path: register, post, bid, accept, start, mark done, send back, confirm, review', async ({
  browser,
}, info) => {
  test.setTimeout(90_000)
  const { viewport, baseURL } = info.project.use
  const open = async () => (await browser.newContext({ viewport, baseURL })).newPage()
  const customer = await open()
  const worker = await open()
  const title = `Leaking tap ${unique()}`

  await test.step('both register and land on their own home screen', async () => {
    await register(customer, 'Sana Tariq', 'hire')
    await expect(customer).toHaveURL(/\/jobs$/)
    await register(worker, 'Adeel Aslam', 'work')
    await expect(worker).toHaveURL(/\/feed$/)
  })

  await test.step('the worker adds a trade', async () => {
    await worker.goto('/profile')
    await worker.getByRole('checkbox', { name: /Plumber/ }).check({ force: true })
    await worker.getByRole('textbox', { name: 'Hourly rate' }).fill('800')
    await worker.getByRole('button', { name: 'Save trades' }).click()
    await expect(worker.getByRole('button', { name: 'Save trades' })).toBeDisabled()
  })

  await test.step('the customer posts a job', async () => {
    await customer.goto('/jobs/new')
    await customer.getByRole('radio', { name: /Plumber/ }).check({ force: true })
    await customer.getByRole('textbox', { name: 'Title' }).fill(title)
    await customer.getByRole('textbox', { name: 'Details' }).fill('The kitchen tap drips all night.')
    await customer.getByRole('textbox', { name: 'Area' }).fill('F-7/2')
    await customer.getByRole('textbox', { name: 'Address' }).fill('House 99, Street 7')
    await customer.getByRole('button', { name: 'Post job' }).click()
    await expect(customer.getByRole('heading', { name: title })).toBeVisible()
  })

  await test.step('the worker finds it, without the address, and bids', async () => {
    await worker.goto('/feed')
    await worker.getByRole('link', { name: title }).click()
    await expect(worker.getByRole('heading', { name: title })).toBeVisible()
    await expect(worker.getByText('House 99')).toHaveCount(0)
    await worker.getByRole('textbox', { name: 'Your price' }).fill('1500')
    await worker.getByRole('button', { name: '1 hour' }).click()
    await worker.getByRole('button', { name: 'Send bid' }).click()
    await expect(worker.getByText('You’ll hear back if it’s accepted')).toBeVisible()
  })

  await test.step('the customer asks for less, and the worker meets them in between', async () => {
    await customer.reload()
    await customer.getByRole('button', { name: 'Ask for a lower price' }).click()
    const ask = customer.getByRole('dialog', { name: 'Ask Adeel for a lower price' })
    await ask.getByRole('textbox', { name: 'Your price' }).fill('1200')
    await ask.getByRole('button', { name: 'Send' }).click()
    await expect(customer.getByText('You asked for Rs 1,200. Waiting')).toBeVisible()
    await worker.goto('/bids')
    await expect(worker.getByText('Rs 1,200')).toBeVisible()
    await worker.getByRole('button', { name: 'New price' }).click()
    const reply = worker.getByRole('dialog')
    await reply.getByRole('textbox', { name: 'Your price' }).fill('1350')
    await reply.getByRole('button', { name: 'Send price' }).click()
    await expect(worker.getByRole('button', { name: 'New price' })).toHaveCount(0)
    await expect(worker.getByText('Rs 1,350')).toBeVisible()
  })

  await test.step('the customer reads the safety notice once, then accepts', async () => {
    await customer.reload()
    await customer.getByRole('button', { name: 'Accept bid' }).click()
    const notice = customer.getByRole('dialog', { name: 'Before your first booking' })
    await expect(notice).toContainText('does not check workers’ IDs')
    await notice.getByRole('button', { name: 'I understand' }).click()
    const confirm = customer.getByRole('dialog', { name: 'Book Adeel Aslam?' })
    await confirm.getByRole('button', { name: 'Not now' }).click()
    // The second time goes straight to the confirmation.
    await customer.getByRole('button', { name: 'Accept bid' }).click()
    await expect(notice).toBeHidden()
    await confirm.getByRole('button', { name: 'Accept bid' }).click()
    await expect(customer).toHaveURL(/\/bookings\/\d+$/)
    await expect(customer.getByText('0300 1234567')).toBeVisible()
    await expect(customer.getByText('Rs 1,350')).toBeVisible()
  })

  await test.step('the worker now sees the address, starts and finishes', async () => {
    await worker.goto(new URL(customer.url()).pathname)
    await expect(worker.getByText('House 99, Street 7')).toBeVisible()
    await worker.getByRole('button', { name: 'Start job' }).click()
    await worker.getByRole('button', { name: 'Mark as done' }).click()
    await worker.getByRole('dialog').getByRole('button', { name: 'Mark as done' }).click()
    await expect(worker.getByRole('button', { name: 'Mark as done' })).toHaveCount(0)
  })

  await test.step('the customer sends it back, and the worker finishes again', async () => {
    await customer.reload()
    await expect(customer.getByRole('button', { name: 'Submit review' })).toHaveCount(0)
    await customer.getByRole('button', { name: 'Not finished' }).click()
    const dialog = customer.getByRole('dialog', { name: 'What isn’t finished?' })
    await dialog.getByRole('textbox').fill('It still drips.')
    await dialog.getByRole('button', { name: 'Send back' }).click()
    await expect(customer.getByRole('button', { name: 'Not finished' })).toHaveCount(0)
    await worker.reload()
    await expect(worker.getByText('It still drips.')).toBeVisible()
    await worker.getByRole('button', { name: 'Mark as done' }).click()
    await worker.getByRole('dialog').getByRole('button', { name: 'Mark as done' }).click()
    await expect(worker.getByText(/Waiting for the customer to confirm/)).toBeVisible()
  })

  await test.step('the customer confirms and leaves a review', async () => {
    await customer.reload()
    await customer.getByRole('button', { name: 'Confirm completion' }).click()
    await customer.getByRole('dialog').getByRole('button', { name: 'Confirm completion' }).click()
    await customer.getByRole('radio', { name: '5 stars' }).click()
    await customer.getByRole('textbox', { name: 'Comment' }).fill('Quick and tidy.')
    await customer.getByRole('button', { name: 'Submit review' }).click()
    await expect(customer.getByRole('button', { name: 'Submit review' })).toHaveCount(0)
    await expect(customer.getByText('Quick and tidy.')).toBeVisible()
  })
})
