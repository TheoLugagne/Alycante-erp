"""API URL routes — built from addon view registration at module load."""

from __future__ import annotations

from django.urls import URLPattern, path


def _build_urlpatterns() -> list[URLPattern]:
    import api.alycante  # noqa: F401 — registers env provider
    from api.alycante import get_env, is_bootstrapping
    from alycante.http.registry import route_registry

    if not is_bootstrapping():
        get_env()
    return route_registry.as_django_urls()


def _reset_url_resolver_state() -> None:
    """Clear cached URL resolver state after in-place ``urlpatterns`` updates."""
    from django.urls.resolvers import URLResolver

    try:
        from config import urls as root_urls
    except ImportError:
        return

    for entry in root_urls.urlpatterns:
        if not isinstance(entry, URLResolver):
            continue
        entry._populated = False
        entry._reverse_dict.clear()
        entry._namespace_dict.clear()
        entry._app_dict.clear()
        entry._callback_strs.clear()
        entry.__dict__.pop("url_patterns", None)
        entry.__dict__.pop("urlconf_module", None)


def refresh_urlpatterns() -> None:
    """Rebuild Django URL patterns from the current route registry."""
    from django.urls import clear_url_caches

    new_patterns = _build_urlpatterns()
    urlpatterns[:] = new_patterns
    _reset_url_resolver_state()
    clear_url_caches()


urlpatterns = _build_urlpatterns()
