import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, request, setAuthToken } from '@/api/http'

describe('http client', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    setAuthToken(null)
  })

  it('injects bearer token and parses json response', async () => {
    setAuthToken('jwt-abc')
    const fetchMock = vi.fn(
      async () => new Response(JSON.stringify({ status: 'ok' }), { status: 200 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(request<{ status: string }>('/healthz')).resolves.toEqual({ status: 'ok' })
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    const headers = init.headers as Headers
    expect(headers.get('Authorization')).toBe('Bearer jwt-abc')
  })

  it('throws ApiError with detail from error response', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(JSON.stringify({ detail: '密码错误', code: 'BAD' }), { status: 401 }),
      ),
    )

    await expect(request('/api/auth/login', { method: 'POST', body: '{}' })).rejects.toMatchObject({
      name: 'Error',
      status: 401,
      message: '密码错误',
      code: 'BAD',
    } satisfies Partial<ApiError>)
  })
})
