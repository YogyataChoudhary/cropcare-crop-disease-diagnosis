import { useCallback, useEffect, useEffectEvent, useState } from 'react'

export interface ApiState<T> {
  data: T | undefined
  error: unknown
  loading: boolean
  reload: () => void
}

interface Done<T> { key: string | null; data: T | undefined; error: unknown }

/**
 * Fetches when `key` changes (null = do not fetch). The previous data stays visible while a new key loads,
 * so filters do not flash the page empty. Requests are aborted on key change and unmount.
 *
 *   const { data, error, loading } = useApi(`overview?${search}`, (signal) => api.overview(params, signal))
 */
export function useApi<T>(key: string | null, fetcher: (signal: AbortSignal) => Promise<T>): ApiState<T> {
  const [nonce, setNonce] = useState(0)
  const reqKey = key === null ? null : `${key}#${nonce}`
  const [done, setDone] = useState<Done<T>>({ key: null, data: undefined, error: null })
  const run = useEffectEvent((signal: AbortSignal) => fetcher(signal))

  useEffect(() => {
    if (reqKey === null) return
    const ctrl = new AbortController()
    run(ctrl.signal).then(
      (data) => { if (!ctrl.signal.aborted) setDone({ key: reqKey, data, error: null }) },
      (error: unknown) => { if (!ctrl.signal.aborted) setDone((d) => ({ key: reqKey, data: d.data, error })) },
    )
    return () => ctrl.abort()
  }, [reqKey])

  const reload = useCallback(() => setNonce((n) => n + 1), [])
  const current = reqKey !== null && done.key === reqKey
  return { data: done.data, error: current ? done.error : null, loading: reqKey !== null && !current, reload }
}
