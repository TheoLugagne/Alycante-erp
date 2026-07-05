import { getStyleModuleLoader } from '../generated/addonModules'
import { fetchStyles } from './api'
import type { StyleDefinition } from './types'

export async function discoverStyles(): Promise<void> {
  const apiStyles = await fetchStyles()

  for (const style of apiStyles) {
    await loadStyle(style)
  }
}

async function loadStyle(style: StyleDefinition): Promise<void> {
  const loader = getStyleModuleLoader(style.addon, style.path)
  if (!loader) {
    console.warn(`No CSS module for ${style.addon}/${style.path}; skipping.`)
    return
  }

  await loader()
}
