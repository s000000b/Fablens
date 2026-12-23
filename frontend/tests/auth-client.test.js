import assert from 'node:assert/strict'
import { test } from 'node:test'
import axios from 'axios'
import { createPinia } from 'pinia'

import { accountApi } from '../src/api/accounts.js'
import { createApi } from '../src/api/client.js'
import { useAuthStore } from '../src/stores/auth.js'

function setup(t, respond) {
  const original = axios.defaults.adapter
  t.after(() => { axios.defaults.adapter = original })
  const requests = []
  const auth = useAuthStore(createPinia())
  auth.startSession({ access: 'old-access', refresh: 'old-refresh' })
  auth.user = { id: 1, username: 'member' }
  let expired = 0
  axios.defaults.adapter = async (config) => {
    const request = {
      url: config.url,
      bearer: config.headers.get('Authorization'),
      body: config.data ? JSON.parse(config.data) : null,
    }
    requests.push(request)
    const [status, data] = await respond(request)
    const response = { config, status, data, headers: {} }
    if (status >= 400) throw new axios.AxiosError('request failed', undefined, config, null, response)
    return response
  }
  const api = createApi({
    baseURL: 'http://localhost/api/v1',
    auth,
    onExpired: () => { expired += 1 },
  })
  return { api, auth, requests, expired: () => expired }
}

const refreshPath = '/accounts/token/refresh/'
const rotated = { access: 'new-access', refresh: 'new-refresh' }
const isOld = (request) => request.bearer === 'Bearer old-access'

test('parallel 401 responses share one refresh and replay with the rotated access token', async (t) => {
  const { api, auth, requests, expired } = setup(t, async (request) => {
    if (request.url === refreshPath) {
      await new Promise((resolve) => setTimeout(resolve, 10))
      return [200, rotated]
    }
    return isOld(request) ? [401, {}] : [200, {}]
  })
  await Promise.all([api.get('/one/'), api.get('/two/')])
  assert.equal(requests.filter((request) => request.url === refreshPath).length, 1)
  assert.equal(requests.filter((request) => request.bearer === 'Bearer new-access').length, 2)
  assert.equal(auth.refresh, 'new-refresh')
  assert.equal(expired(), 0)
})

test('failed refresh clears the session once and does not replay', async (t) => {
  const { api, auth, requests, expired } = setup(t, () => [401, {}])
  const results = await Promise.allSettled([api.get('/one/'), api.get('/two/')])
  assert.ok(results.every(({ status }) => status === 'rejected'))
  assert.equal(requests.filter((request) => request.url === refreshPath).length, 1)
  assert.equal(auth.isAuthenticated, false)
  assert.equal(auth.user, null)
  assert.equal(expired(), 1)
})

test('a refreshed access token rejected again expires the current session without another refresh', async (t) => {
  const { api, auth, requests, expired } = setup(t, (request) =>
    request.url === refreshPath ? [200, rotated] : [401, {}],
  )
  await assert.rejects(api.get('/protected/'), { status: 401 })
  assert.equal(requests.filter((request) => request.url === refreshPath).length, 1)
  assert.equal(auth.isAuthenticated, false)
  assert.equal(auth.user, null)
  assert.equal(expired(), 1)
})

test('forbidden and invalid login responses do not refresh or clear another session', async (t) => {
  const { api, auth, requests, expired } = setup(t, (request) =>
    request.url === '/accounts/token/' ? [401, {}] : [403, {}],
  )
  await assert.rejects(api.get('/forbidden/'), { status: 403 })
  await assert.rejects(accountApi(api).login({ username: 'wrong', password: 'wrong' }), { status: 401 })
  assert.equal(requests.length, 2)
  assert.equal(requests[1].bearer, undefined)
  assert.equal(auth.isAuthenticated, true)
  assert.equal(expired(), 0)
})

test('logout retry sends the rotated refresh token', async (t) => {
  const { api, requests } = setup(t, (request) => {
    if (request.url === refreshPath) return [200, rotated]
    return isOld(request) ? [401, {}] : [204, undefined]
  })
  await accountApi(api).logout()
  assert.deepEqual(requests.map(({ url, body }) => [url, body?.refresh]), [
    ['/accounts/logout/', 'old-refresh'],
    [refreshPath, 'old-refresh'],
    ['/accounts/logout/', 'new-refresh'],
  ])
})
