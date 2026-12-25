import { defineConfig } from 'i18next-cli'

export default defineConfig({
  locales: ['en', 'fr'],
  extract: {
    input: ['src/**/*.{ts,tsx}', '../alycante/addons/**/views/*.{ts,tsx}'],
    output: 'src/i18n/locales/{{language}}/{{namespace}}.json',
    defaultNS: 'common',
    keySeparator: '.',
    nsSeparator: ':',
    // Untranslated keys show their own name, in every locale.
    defaultValue: (key, _namespace, _language, value) => value || key,
    // Some keys are built at runtime (e.g. `budget.kind.${kind}`), which the
    // extractor cannot always see: never delete keys automatically.
    removeUnusedKeys: false,
    sort: true,
  },
})
