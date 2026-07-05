import fs from 'node:fs'
import path from 'node:path'

export function projectRootFromConfig(configDir: string): string {
  return path.resolve(configDir, '..')
}

export function resolveEnvPath(projectRoot: string, raw: string | undefined, defaultRel: string): string {
  const value = (raw ?? defaultRel).trim()
  return path.isAbsolute(value) ? path.resolve(value) : path.resolve(projectRoot, value)
}

export function getAddonsRoots(projectRoot: string, env: Record<string, string>): string[] {
  const roots: string[] = []
  const seen = new Set<string>()

  const primary = resolveEnvPath(projectRoot, env.ALYCANTE_ADDONS_PATH, 'alycante/addons')
  if (fs.existsSync(primary)) {
    roots.push(primary)
    seen.add(primary)
  }

  const customRaw = env.CUSTOM_ADDONS_PATH?.trim()
  if (customRaw) {
    const custom = resolveEnvPath(projectRoot, customRaw, 'addons')
    if (fs.existsSync(custom) && !seen.has(custom)) {
      roots.push(custom)
      seen.add(custom)
    }
  }

  return roots
}

export function fsGlobPrefix(root: string): string {
  const absolute = path.resolve(root).replace(/\\/g, '/')
  return `/@fs${absolute}`
}
