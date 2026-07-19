import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { addonModulesPlugin } from './vite.addonModulesPlugin.ts'
import { getAddonsRoots, projectRootFromConfig } from './vite.addons.ts'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const projectRoot = projectRootFromConfig(__dirname)

function addonAliases(addonsRoots: string[]): Record<string, string> {
  const aliases: Record<string, string> = {}

  for (const addonsRoot of addonsRoots) {
    if (!fs.existsSync(addonsRoot)) {
      continue
    }

    for (const entry of fs.readdirSync(addonsRoot, { withFileTypes: true })) {
      if (!entry.isDirectory() || entry.name === 'core' || entry.name in aliases) {
        continue
      }

      const viewsDir = path.join(addonsRoot, entry.name, 'views')
      if (fs.existsSync(viewsDir)) {
        aliases[`@addons/${entry.name}`] = viewsDir
      }

      const stylesDir = path.join(addonsRoot, entry.name, 'styles')
      if (fs.existsSync(stylesDir)) {
        aliases[`@addons/${entry.name}/styles`] = stylesDir
      }
    }
  }

  return aliases
}

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, projectRoot, '')
  const addonsRoots = getAddonsRoots(projectRoot, env)

  return {
    plugins: [react(), addonModulesPlugin(projectRoot, env)],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
        '@app': path.resolve(__dirname, './src'),
        react: path.resolve(__dirname, 'node_modules/react'),
        'react-dom': path.resolve(__dirname, 'node_modules/react-dom'),
        'react-router-dom': path.resolve(__dirname, 'node_modules/react-router-dom'),
        'react-i18next': path.resolve(__dirname, 'node_modules/react-i18next'),
        i18next: path.resolve(__dirname, 'node_modules/i18next'),
        'react/jsx-runtime': path.resolve(__dirname, 'node_modules/react/jsx-runtime.js'),
        'react/jsx-dev-runtime': path.resolve(__dirname, 'node_modules/react/jsx-dev-runtime.js'),
        ...addonAliases(addonsRoots),
      },
    },
    server: {
      fs: {
        allow: [projectRoot, ...addonsRoots],
      },
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
    test: {
      environment: 'node',
      include: ['tests/**/*.test.ts', 'tests/**/*.test.tsx'],
      setupFiles: ['tests/setupI18n.ts'],
    },
  }
})
