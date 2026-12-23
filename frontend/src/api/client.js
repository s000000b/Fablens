import axios from 'axios'

export const apiKey = Symbol('api')

export function createApi({ baseURL, auth, onExpired }) {
  const config = { baseURL, allowAbsoluteUrls: false, timeout: 10000 }
  const api = axios.create(config)
  // The refresh request uses its own client so a refresh 401 cannot trigger another refresh.
  const tokens = axios.create(config)
  let pendingRefresh

  async function expireSession(sessionId) {
    if (auth.sessionId !== sessionId) return
    auth.clearSession()
    await onExpired()
  }

  function refreshSession(sessionId) {
    if (pendingRefresh?.sessionId === sessionId) {
      return pendingRefresh.result
    }

    const pending = { sessionId }
    pending.result = tokens.post('/accounts/token/refresh/', { refresh: auth.refresh })
      .then(({ data }) => {
        if (auth.sessionId !== sessionId) return false
        if (!data?.access || !data?.refresh) {
          throw new Error('토큰 갱신 응답에 필요한 값이 없습니다.')
        }
        auth.rotateTokens(data)
        return true
      })
      .catch(async () => {
        await expireSession(sessionId)
        return false
      })
      .finally(() => {
        if (pendingRefresh === pending) pendingRefresh = undefined
      })
    pendingRefresh = pending
    return pending.result
  }

  api.interceptors.request.use((request) => {
    if (request.skipAuth) return request
    request.authSession ??= auth.sessionId
    if (request.authSession !== auth.sessionId) {
      throw new axios.CanceledError('인증 세션이 변경되었습니다.')
    }
    request.sentAccess = auth.access
    if (auth.access) request.headers.set('Authorization', `Bearer ${auth.access}`)
    if (request.useCurrentRefresh) request.data = { refresh: auth.refresh }
    return request
  })

  api.interceptors.response.use(undefined, async (error) => {
    const request = error.config
    if (error.response?.status !== 401 || !request || request.skipAuth ||
        request.authSession !== auth.sessionId) {
      throw error
    }

    if (request.retried) {
      if (request.sentAccess === auth.access) await expireSession(request.authSession)
      throw error
    }

    if (!auth.refresh) {
      await expireSession(request.authSession)
      throw error
    }

    request.retried = true
    // Another request may have refreshed the session before this 401 arrived.
    const ready = request.sentAccess !== auth.access || await refreshSession(request.authSession)
    if (!ready || request.authSession !== auth.sessionId) throw error
    return api(request)
  })

  return api
}
