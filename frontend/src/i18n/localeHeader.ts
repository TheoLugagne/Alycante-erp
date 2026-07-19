let acceptLanguage = 'en'

export function setAcceptLanguage(locale: string): void {
  acceptLanguage = locale
}

export function getAcceptLanguage(): string {
  return acceptLanguage
}
