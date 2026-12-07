// Small data hooks for the API: one resource, or a paginated list with "Show more".
// Each guards against responses that arrive after the inputs have changed.

import { useCallback, useEffect, useRef, useState, type DependencyList } from 'react'
import type { Page } from './types'

export interface Resource<T> {
  data: T | null
  error: unknown
  loading: boolean
  reload: () => void
  /** Replace the data with a fresh copy the server sent back after an action. */
  set: (data: T) => void
}

export function useResource<T>(load: () => Promise<T>, deps: DependencyList): Resource<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let live = true
    setLoading(true)
    setError(null)
    load()
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e))
      .finally(() => live && setLoading(false))
    return () => {
      live = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  return { data, error, loading, reload, set: setData }
}

export interface PagedList<T> {
  items: T[]
  error: unknown
  /** The first page is loading: show a skeleton. */
  loading: boolean
  /** A later page is loading: the "Show more" button spins. */
  loadingMore: boolean
  /** Loading a later page failed; the items already shown stay. */
  moreError: unknown
  hasMore: boolean
  loadMore: () => void
  reload: () => void
}

export function usePaged<T>(fetchPage: (page: number) => Promise<Page<T>>, deps: DependencyList): PagedList<T> {
  const [items, setItems] = useState<T[]>([])
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [moreError, setMoreError] = useState<unknown>(null)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [tick, setTick] = useState(0)
  // Bumped on every reset, so a late "Show more" response for old inputs is dropped.
  const generation = useRef(0)
  // Always call the latest fetchPage; declared first, so it updates before the load below runs.
  const fetchRef = useRef(fetchPage)
  useEffect(() => {
    fetchRef.current = fetchPage
  })

  useEffect(() => {
    const gen = ++generation.current
    setLoading(true)
    setError(null)
    setMoreError(null)
    fetchRef
      .current(1)
      .then((p) => {
        if (gen !== generation.current) return
        setItems(p.items)
        setHasMore(p.has_more)
        setPage(1)
      })
      .catch((e) => gen === generation.current && setError(e))
      .finally(() => gen === generation.current && setLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])

  const loadMore = useCallback(() => {
    const gen = generation.current
    const next = page + 1
    setLoadingMore(true)
    setMoreError(null)
    fetchRef
      .current(next)
      .then((p) => {
        if (gen !== generation.current) return
        setItems((old) => [...old, ...p.items])
        setHasMore(p.has_more)
        setPage(next)
      })
      .catch((e) => gen === generation.current && setMoreError(e))
      .finally(() => gen === generation.current && setLoadingMore(false))
  }, [page])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  return { items, error, loading, loadingMore, moreError, hasMore, loadMore, reload }
}
