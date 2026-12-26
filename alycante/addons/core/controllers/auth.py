"""Authentication HTTP endpoints."""

from __future__ import annotations

from typing import Any

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from alycante.addons.core.models.parameters import CoreParameters
from alycante.addons.core.models.users import CoreUsers
from alycante.exceptions import ValidationError
from alycante.http.auth import get_request_uid, login_user, logout_user
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import (
    AuthenticatedAPIView,
    PublicAPIView,
    orm_error_response,
)
from alycante.i18n import _

MIN_PASSWORD_LENGTH = 8
INVALID_CREDENTIALS_MSG = _("Invalid email or password.")
PROFILE_FIELDS = ("name", "email", "is_active", "is_superuser", "groups")


def _group_ids(value: Any) -> list[int]:
    ids: list[int] = []
    for item in value or []:
        if isinstance(item, dict):
            raw = item.get("id")
            if raw is not None:
                ids.append(int(raw))
            continue
        ids.append(int(item))
    return ids


def _user_profile(user: Any) -> dict[str, Any]:
    """Return a JSON-safe user profile without password fields."""
    row = dict(user.read(list(PROFILE_FIELDS))[0])
    if "groups" in row:
        row["group_ids"] = _group_ids(row.pop("groups"))
    else:
        row.setdefault("group_ids", [])
    return row


def _validate_password(password: Any) -> str | None:
    if password is None or password == "":
        return _("Password is required.")
    if len(str(password)) < MIN_PASSWORD_LENGTH:
        return _("Password must be at least %(length)s characters.") % {
            "length": MIN_PASSWORD_LENGTH
        }
    return None


def _validate_register_payload(data: Any) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(data, dict):
        return None, _("Invalid request body.")

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    password = data.get("password")

    if not name:
        return None, _("Name is required.")
    if not email:
        return None, _("Email is required.")

    password_error = _validate_password(password)
    if password_error is not None:
        return None, password_error

    return {"name": name, "email": email, "password": password}, None


def _validate_profile_patch(data: Any) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(data, dict):
        return None, _("Invalid request body.")

    values: dict[str, Any] = {}
    if "name" in data:
        name = str(data["name"]).strip()
        if not name:
            return None, _("Name is required.")
        values["name"] = name
    if "email" in data:
        email = str(data["email"]).strip()
        if not email:
            return None, _("Email is required.")
        values["email"] = email
    if "password" in data:
        password = data["password"]
        if password not in (None, ""):
            password_error = _validate_password(password)
            if password_error is not None:
                return None, password_error
            values["password"] = password

    return values, None


@route(
    "auth/register/",
    name="core.auth.register",
    module="core",
    methods=("POST",),
)
class AuthRegisterView(PublicAPIView):
    def post(self, request: Request) -> Response:
        env = get_env().sudo()
        if not CoreParameters._registration_allowed(env):
            return Response(
                {"error": _("Registration is disabled.")},
                status=status.HTTP_403_FORBIDDEN,
            )

        payload, error = _validate_register_payload(request.data)
        if error is not None:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)

        assert payload is not None
        Users = env["core.users"]

        if Users.search([("email", "=", payload["email"])], limit=1):
            return Response(
                {"error": _("A user with this email already exists.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = Users.create(
                {
                    "name": payload["name"],
                    "email": payload["email"],
                    "password": payload["password"],
                    "is_active": True,
                    "is_superuser": False,
                }
            )
            internal = env["core.groups"].search([("name", "=", "Internal")], limit=1)
            if internal:
                user.write({"groups": [internal.id]})
        except ValidationError as exc:
            return orm_error_response(exc)

        login_user(request, user.id)
        return Response(_user_profile(user), status=status.HTTP_201_CREATED)


@route(
    "auth/login/",
    name="core.auth.login",
    module="core",
    methods=("POST",),
)
class AuthLoginView(PublicAPIView):
    def post(self, request: Request) -> Response:
        data = request.data
        if not isinstance(data, dict):
            return Response(
                {"error": INVALID_CREDENTIALS_MSG},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        email = str(data.get("email", "")).strip()
        password = data.get("password")
        if not email or password in (None, ""):
            return Response(
                {"error": INVALID_CREDENTIALS_MSG},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        env = get_env()
        user = CoreUsers.authenticate(env, email, str(password))
        if not user:
            return Response(
                {"error": INVALID_CREDENTIALS_MSG},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        login_user(request, user.id)
        return Response(_user_profile(user))


@route(
    "auth/logout/",
    name="core.auth.logout",
    module="core",
    methods=("POST",),
)
class AuthLogoutView(PublicAPIView):
    def post(self, request: Request) -> Response:
        logout_user(request)
        return Response({"status": "ok"})


@route(
    "auth/me/",
    name="core.auth.me",
    module="core",
    methods=("GET", "PATCH"),
)
class AuthMeView(AuthenticatedAPIView):
    def _current_user(self, request: Request) -> Any:
        uid = get_request_uid(request)
        assert uid is not None
        env = get_env().sudo()
        user = env["core.users"].browse(uid).exists()
        assert user is not None
        return user

    def get(self, request: Request) -> Response:
        return Response(_user_profile(self._current_user(request)))

    def patch(self, request: Request) -> Response:
        values, error = _validate_profile_patch(request.data)
        if error is not None:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)

        user = self._current_user(request)
        if not values:
            return Response(_user_profile(user))

        try:
            user.write(values)
        except ValidationError as exc:
            return orm_error_response(exc)

        return Response(_user_profile(user))
