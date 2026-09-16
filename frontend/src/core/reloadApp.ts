/** Full page reload so routes, menus, and i18n re-bootstrap from the server.

Apache (and similar static hosts) only have a real file at ``/`` → ``index.html``.
Reloading a client route such as ``/core/modules`` therefore 404s even though the
module action succeeded. Bounce through ``/#/path`` (the hash is not sent to the
server), then restore the pathname before React Router mounts.
*/

function appRoot(): string {
  const base = import.meta.env.BASE_URL || '/'
  return base.endsWith('/') ? base : `${base}/`
}

export function restorePathFromReloadHash(): void {
  if (typeof window === 'undefined') {
    return
  }
  const hash = window.location.hash
  if (!hash.startsWith('#/')) {
    return
  }
  window.history.replaceState(null, '', hash.slice(1))
}

export function reloadApp(): void {
  const { pathname, search } = window.location
  if (pathname === '/' || pathname === '') {
    window.location.reload()
    return
  }
  window.location.replace(`${appRoot()}#${pathname}${search}`)
}
