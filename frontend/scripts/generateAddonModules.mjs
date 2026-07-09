import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const projectRoot = path.resolve(frontendDir, '..')

function loadEnvFile(filePath) {
  if (!fs.existsSync(filePath)) {
    return {}
  }

  const env = {}
  for (const line of fs.readFileSync(filePath, 'utf-8').split('\n')) {
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith('#')) {
      continue
    }
    const separator = trimmed.indexOf('=')
    if (separator === -1) {
      continue
    }
    const key = trimmed.slice(0, separator).trim()
    const value = trimmed.slice(separator + 1).trim()
    if (!(key in env)) {
      env[key] = value
    }
  }
  return env
}

const env = { ...loadEnvFile(path.join(projectRoot, '.env')), ...process.env }

function resolveEnvPath(raw, defaultRel) {
  const value = (raw ?? defaultRel).trim()
  return path.isAbsolute(value) ? path.resolve(value) : path.resolve(projectRoot, value)
}

function getAddonsRoots(env) {
  const roots = []
  const seen = new Set()

  const primary = resolveEnvPath(env.ALYCANTE_ADDONS_PATH, 'alycante/addons')
  if (fs.existsSync(primary)) {
    roots.push(primary)
    seen.add(primary)
  }

  const customRaw = env.CUSTOM_ADDONS_PATH?.trim()
  if (customRaw) {
    const custom = resolveEnvPath(customRaw, 'addons')
    if (fs.existsSync(custom) && !seen.has(custom)) {
      roots.push(custom)
    }
  }

  return roots
}

function relativeImportPath(fromDir, targetRoot, pattern) {
  let relative = path.relative(fromDir, targetRoot).replace(/\\/g, '/')
  if (!relative.startsWith('.')) {
    relative = `./${relative}`
  }
  return `${relative}/${pattern}`
}

function buildGeneratedSource(addonsRoots, fromDir) {
  const pageRoots = addonsRoots.map((root, index) => ({
    varName: `pageModulesRoot${index}`,
    glob: relativeImportPath(fromDir, root, '*/views/*.tsx'),
  }))
  const styleRoots = addonsRoots.map((root, index) => ({
    varName: `styleModulesRoot${index}`,
    glob: relativeImportPath(fromDir, root, '*/styles/*.css'),
  }))

  const pageDecls = pageRoots
    .map(({ varName, glob }) => `const ${varName} = import.meta.glob('${glob}');`)
    .join('\n')
  const styleDecls = styleRoots
    .map(({ varName, glob }) => `const ${varName} = import.meta.glob('${glob}');`)
    .join('\n')

  const pageMerge = pageRoots.map(({ varName }) => `  ...${varName},`).join('\n')
  const styleMerge = styleRoots.map(({ varName }) => `  ...${varName},`).join('\n')

  return `/* Auto-generated from ALYCANTE_ADDONS_PATH / CUSTOM_ADDONS_PATH — do not edit. */

import { resolveTransitivePageExtensions } from '../core/viewInheritance/pageExtensionLoader';

${pageDecls || 'const pageModulesRoot0 = {};'}

const pageModules = {
${pageMerge || '  ...pageModulesRoot0,'}
};

export function getPageModuleLoader(addon: string, component: string) {
  const suffix = \`/\${addon}/views/\${component}.tsx\`;
  for (const [modulePath, loader] of Object.entries(pageModules)) {
    if (modulePath.endsWith(suffix)) {
      return loader as () => Promise<{ default: import('react').ComponentType<import('../core/types').AddonPageProps> }>;
    }
  }
  return undefined;
}

function addonFromViewModulePath(modulePath: string): string {
  const match = modulePath.match(/\\/([^/]+)\\/views\\/[^/]+\\.tsx$/);
  return match?.[1] ?? 'unknown';
}

export async function loadPageExtensions(
  parentPageId: string,
): Promise<import('../core/viewInheritance/types').PageExtensionModule[]> {
  const candidates = await Promise.all(
    Object.entries(pageModules).map(async ([modulePath, loader]) => {
      const mod = await (loader as () => Promise<{
        pageDefinition?: { id?: string; inherit?: string; sequence?: number };
        viewPatches?: readonly import('../core/viewInheritance/types').ViewPatch[];
        default?: import('react').ComponentType;
        [key: string]: unknown;
      }>)();

      const inherit = mod.pageDefinition?.inherit;
      if (!inherit) {
        return null;
      }

      const pageId = mod.pageDefinition?.id;
      if (!pageId) {
        return null;
      }

      return {
        pageId,
        inherit,
        addon: addonFromViewModulePath(modulePath),
        sequence: mod.pageDefinition?.sequence ?? 10,
        viewPatches: mod.viewPatches,
        module: mod as Record<string, unknown>,
      };
    }),
  );

  return resolveTransitivePageExtensions(
    candidates.filter((extension): extension is NonNullable<typeof extension> => extension !== null),
    parentPageId,
  );
}

${styleDecls || 'const styleModulesRoot0 = {};'}

const styleModules = {
${styleMerge || '  ...styleModulesRoot0,'}
};

export function getStyleModuleLoader(addon: string, stylePath: string) {
  const suffix = \`/\${addon}/\${stylePath}\`;
  for (const [modulePath, loader] of Object.entries(styleModules)) {
    if (modulePath.endsWith(suffix)) {
      return loader as () => Promise<unknown>;
    }
  }
  return undefined;
}
`
}

const outputDir = path.join(frontendDir, 'src/generated')
const outputFile = path.join(outputDir, 'addonModules.ts')
const addonsRoots = getAddonsRoots(env)

fs.mkdirSync(outputDir, { recursive: true })
fs.writeFileSync(outputFile, buildGeneratedSource(addonsRoots, outputDir), 'utf-8')
console.log(`Generated ${path.relative(projectRoot, outputFile)}`)
