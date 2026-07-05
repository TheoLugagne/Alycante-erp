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


def refresh_urlpatterns() -> None:
    """Rebuild Django URL patterns from the current route registry."""
    global urlpatterns

    from django.urls import clear_url_caches

    urlpatterns = _build_urlpatterns()
    clear_url_caches()


urlpatterns = _build_urlpatterns()
