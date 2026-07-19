module.exports = {
  locales: ['en', 'fr'],
  defaultNamespace: 'common',
  output: 'src/i18n/locales/$LOCALE/$NAMESPACE.json',
  input: ['src/**/*.{ts,tsx}', '../alycante/addons/**/views/*.{ts,tsx}'],
  defaultValue: (locale, namespace, key, value) => value ?? key,
  keySeparator: '.',
  namespaceSeparator: ':',
  createOldCatalogs: false,
  sort: true,
  verbose: false,
}
