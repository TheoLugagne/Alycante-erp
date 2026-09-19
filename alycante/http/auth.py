"""Session-based authentication helpers for HTTP requests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.http import HttpRequest

if TYPE_CHECKING:
    from alycante.orm.environments import Environment

SESSION_USER_KEY = "alycante_uid"


def get_request_uid(request: HttpRequest) -> int | None:
    """Return the authenticated user id stored in the session, if any."""
    raw = request.session.get(SESSION_USER_KEY)
    if raw is None:
        return None
    try:
        uid = int(raw)
    except (TypeError, ValueError):
        return None
    return uid if uid > 0 else None


def login_user(request: HttpRequest, user_id: int) -> None:
    """Persist *user_id* in the request session."""
    request.session[SESSION_USER_KEY] = int(user_id)
    request.session.modified = True


def logout_user(request: HttpRequest) -> None:
    """Clear the authenticated user from the request session."""
    request.session.pop(SESSION_USER_KEY, None)
    request.session.modified = True


def env_for_uid(base: Environment, uid: int | None) -> Environment:
    """Return *base* or a copy scoped to *uid* when a session user is set."""
    if uid is None:
        return base
    return base.with_user(uid)


def get_authenticated_env(request: HttpRequest) -> Environment:
    """Return the shared ORM environment scoped to the session user."""
    from api.alycante import get_base_env

    return env_for_uid(get_base_env(), get_request_uid(request))


__all__ = [
    "SESSION_USER_KEY",
    "env_for_uid",
    "get_authenticated_env",
    "get_request_uid",
    "login_user",
    "logout_user",
]
