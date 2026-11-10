export function resolveActionApi(api: string, selectedIds: number[]): string | null {
  if (!api.includes('<id>')) {
    return api
  }
  if (selectedIds.length !== 1) {
    return null
  }
  return api.replaceAll('<id>', String(selectedIds[0]))
}
