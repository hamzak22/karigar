// Categories change only on a re-seed (the server sends max-age=3600), so the app fetches
// them once per session and shares the result. A failed fetch is forgotten so it can retry.

import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import type { Category } from './types'

let cached: Promise<Category[]> | null = null

function loadCategories() {
  cached ??= api.categories().catch((e) => {
    cached = null
    throw e
  })
  return cached
}

export function useCategories() {
  const [categories, setCategories] = useState<Category[] | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let live = true
    setError(null)
    loadCategories()
      .then((c) => live && setCategories(c))
      .catch((e) => live && setError(e))
    return () => {
      live = false
    }
  }, [tick])

  const retry = useCallback(() => setTick((t) => t + 1), [])
  return { categories, error, retry }
}
