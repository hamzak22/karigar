import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { api, ApiError, errorMessage, setToken, setUnauthorizedHandler } from './api'

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => {
  vi.unstubAllGlobals()
  setToken(null)
  setUnauthorizedHandler(null)
})

const answer = (status: number, body?: unknown, headers?: HeadersInit) =>
  fetchMock.mockResolvedValue(new Response(body === undefined ? null : JSON.stringify(body), { status, headers }))

const failure = (promise: Promise<unknown>) =>
  promise.then(
    () => {
      throw new Error('expected a failure')
    },
    (err: unknown) => err as ApiError,
  )

describe('REQ-COM-5 error bodies', () => {
  test('keep their code, message and field errors', async () => {
    answer(422, { code: 'VALIDATION_ERROR', message: 'Check the form', fields: { title: 'Too short' } })
    const err = await failure(api.job(1))
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 422, code: 'VALIDATION_ERROR', message: 'Check the form' })
    expect(err.fields).toEqual({ title: 'Too short' })
  })

  test('a reply that is not ours still gives a plain message', async () => {
    fetchMock.mockResolvedValue(new Response('<html>Bad gateway</html>', { status: 502 }))
    const err = await failure(api.job(1))
    expect(err).toMatchObject({ status: 502, code: 'HTTP_ERROR' })
    expect(errorMessage(err)).not.toMatch(/html|502/i)
  })

  test('a login throttle says how long to wait', async () => {
    answer(429, { code: 'LOGIN_THROTTLED', message: 'Wait' }, { 'Retry-After': '60' })
    expect((await failure(api.login({ email: 'a@b.pk', password: 'x' }))).retryAfter).toBe(60)
  })
})

test('REQ-AUTH-8 the token is sent, and a 401 ends the session', async () => {
  const ended = vi.fn()
  setUnauthorizedHandler(ended)
  setToken('abc')
  answer(401, { code: 'SESSION_EXPIRED', message: 'Log in again' })
  await failure(api.me())
  expect(fetchMock.mock.calls[0][1]?.headers).toMatchObject({ Authorization: 'Bearer abc' })
  expect(ended).toHaveBeenCalledOnce()
})

test('a wrong password does not count as an ended session', async () => {
  const ended = vi.fn()
  setUnauthorizedHandler(ended)
  answer(401, { code: 'INVALID_CREDENTIALS', message: 'Not correct' })
  await failure(api.login({ email: 'a@b.pk', password: 'x' }))
  expect(ended).not.toHaveBeenCalled()
})

test('NFR-REL-3 no connection and a timeout each explain themselves', async () => {
  fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))
  expect((await failure(api.job(1))).code).toBe('NETWORK_ERROR')

  fetchMock.mockRejectedValue(new DOMException('', 'TimeoutError'))
  expect((await failure(api.job(1))).message).toMatch(/try again/)
  // A write may have gone through, so it must not just say "try again".
  expect((await failure(api.cancelJob(1))).message).toMatch(/Check whether it went through/)
})

test('empty filters are left out of the address, and 204 has no body', async () => {
  answer(200, { items: [] })
  await api.feed(1)
  expect(fetchMock.mock.calls[0][0]).toBe('/api/jobs/feed?page=1&size=20')
  answer(204)
  expect(await api.saveJob(5)).toBeUndefined()
})
