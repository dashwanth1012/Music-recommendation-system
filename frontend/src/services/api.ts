import axios, { AxiosError } from 'axios'

const baseURL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'
const transientRetryStatuses = new Set([408, 425, 429, 500, 502, 503, 504])
const retryablePostPaths = ['/feedback/submit', '/recommendations/generate']
const maxTransientRetries = 2

export const api = axios.create({
  baseURL,
  timeout: 30000,
})

function getAccessToken() {
  return localStorage.getItem('access_token')
}

function getRefreshToken() {
  return localStorage.getItem('refresh_token')
}

api.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let refreshing = false
type PendingRequest = {
  resolve: (token: string) => void
  reject: (error: unknown) => void
}

let queue: PendingRequest[] = []

function resolveQueue(token: string) {
  queue.forEach((request) => request.resolve(token))
  queue = []
}

function rejectQueue(error: unknown) {
  queue.forEach((request) => request.reject(error))
  queue = []
}

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function isRetryableRequest(error: AxiosError, originalRequest: Record<string, any>) {
  const method = String(originalRequest.method ?? 'get').toLowerCase()
  const url = String(originalRequest.url ?? '')
  const status = error.response?.status
  const code = (error as any).code as string | undefined

  if (status === 401) {
    return false
  }
  if (code === 'ERR_CANCELED') {
    return !Boolean(originalRequest.signal?.aborted)
  }

  const transientFailure = !status || transientRetryStatuses.has(status) || code === 'ECONNABORTED'
  if (!transientFailure) {
    return false
  }

  if (method === 'get' || method === 'head' || method === 'options') {
    return true
  }
  if (method === 'post') {
    return retryablePostPaths.some((path) => url.includes(path))
  }
  return false
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as Record<string, any> | undefined
    if (!originalRequest) {
      return Promise.reject(error)
    }

    const transientRetryCount = Number(originalRequest._transientRetryCount ?? 0)
    if (isRetryableRequest(error, originalRequest) && transientRetryCount < maxTransientRetries) {
      originalRequest._transientRetryCount = transientRetryCount + 1
      const delay = (300 * 2 ** transientRetryCount) + Math.floor(Math.random() * 180)
      await sleep(delay)
      return api(originalRequest)
    }

    if (error.response?.status !== 401 || originalRequest._authRetry) {
      return Promise.reject(error)
    }

    const refreshToken = getRefreshToken()
    if (!refreshToken) {
      return Promise.reject(error)
    }

    if (refreshing) {
      return new Promise((resolve, reject) => {
        queue.push({
          resolve: (token: string) => {
            originalRequest.headers = originalRequest.headers ?? {}
            originalRequest.headers.Authorization = `Bearer ${token}`
            resolve(api(originalRequest))
          },
          reject: (refreshError: unknown) => reject(refreshError),
        })
      })
    }

    refreshing = true
    originalRequest._authRetry = true

    try {
      const response = await axios.post(`${baseURL}/auth/refresh`, { refresh_token: refreshToken })
      const { access_token, refresh_token } = response.data
      localStorage.setItem('access_token', access_token)
      localStorage.setItem('refresh_token', refresh_token)
      resolveQueue(access_token)
      originalRequest.headers = originalRequest.headers ?? {}
      originalRequest.headers.Authorization = `Bearer ${access_token}`
      return api(originalRequest)
    } catch (refreshError) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      localStorage.removeItem('user')
      rejectQueue(refreshError)
      return Promise.reject(refreshError)
    } finally {
      refreshing = false
    }
  },
)
