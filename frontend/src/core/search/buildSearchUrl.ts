export function buildSearchUrl(
  apiRoute: string,
  searchConfig: Record<string, string> | undefined,
  query: string,
): string {
  const trimmed = query.trim()
  if (!trimmed || !searchConfig) {
    return apiRoute
  }

  const [firstKey] = Object.keys(searchConfig)
  if (!firstKey) {
    return apiRoute
  }

  const separator = apiRoute.includes('?') ? '&' : '?'
  return `${apiRoute}${separator}${encodeURIComponent(firstKey)}=${encodeURIComponent(trimmed)}`
}
