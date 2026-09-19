"""Locale resolution helpers for HTTP requests."""

from __future__ import annotations

from django.conf import settings

SUPPORTED_LANGUAGES = frozenset(code for code, _ in settings.LANGUAGES)


def normalize_language_code(code: str | None) -> str | None:
    """Map a locale code to a supported Alycante language."""
    if not code:
        return None
    normalized = code.replace("_", "-").lower()
    primary = normalized.split("-", 1)[0]
    if primary in SUPPORTED_LANGUAGES:
        return primary
    return None


def default_language_from_parameters() -> str:
    """Read the instance default language from ``core.parameters``."""
    from alycante.http.env import get_env

    fallback = normalize_language_code(settings.LANGUAGE_CODE) or "en"
    try:
        from api.alycante import is_bootstrapping

        if is_bootstrapping():
            return fallback
    except ImportError:
        pass
    env = get_env().sudo()
    if "core.parameters" not in env.registry:
        return fallback

    Parameters = env["core.parameters"]
    record = Parameters.search([], limit=1)
    if not record:
        return fallback

    rows = record.read(["default_language"])
    if not rows:
        return fallback

    configured = normalize_language_code(rows[0].get("default_language"))
    return configured or fallback


__all__ = [
    "SUPPORTED_LANGUAGES",
    "default_language_from_parameters",
    "normalize_language_code",
]
