"""Model-level and record-level access checks for the ORM."""

from __future__ import annotations

from typing import Any, Iterable

from alycante.exceptions import AccessError, ValidationError

_PERM_FIELDS = {
    "read": "perm_read",
    "write": "perm_write",
    "create": "perm_create",
    "unlink": "perm_unlink",
}

OWNER_FIELDS = ("user_id", "group_id")


def access_enforced(env: Any) -> bool:
    """Return whether ACL models are available on *env*."""
    registry = getattr(env, "registry", None)
    if registry is None:
        return False
    return "core.model.access" in registry and "core.users" in registry


def has_owner_fields(model: Any) -> bool:
    fields = getattr(model, "_fields", None) or {}
    return "user_id" in fields and "group_id" in fields


def _as_expression(domain: list[Any]) -> list[Any]:
    if not domain:
        return []
    if any(isinstance(term, str) and term in {"&", "|", "!"} for term in domain):
        return list(domain)
    if len(domain) == 1:
        return list(domain)
    return ["&"] * (len(domain) - 1) + list(domain)


def and_domains(left: Iterable[Any] | None, right: Iterable[Any] | None) -> list[Any]:
    """Return the conjunction of two domains in prefix notation."""
    left_list = _as_expression(list(left or []))
    right_list = _as_expression(list(right or []))
    if not left_list:
        return right_list
    if not right_list:
        return left_list
    return ["&", *left_list, *right_list]


def _user_info(env: Any) -> dict[str, Any]:
    cached = env._access_cache.get("user")
    if cached is not None:
        return cached

    info: dict[str, Any] = {
        "exists": False,
        "is_superuser": False,
        "groups": [],
    }
    if "core.users" not in env.registry:
        env._access_cache["user"] = info
        return info

    sudo = env.sudo()
    user = sudo["core.users"].browse(env.uid).exists()
    if not user:
        env._access_cache["user"] = info
        return info

    rows = user.read(["is_superuser", "groups"])
    row = rows[0] if rows else {}
    info = {
        "exists": True,
        "is_superuser": row.get("is_superuser") is True,
        "groups": [int(group_id) for group_id in (row.get("groups") or [])],
    }
    env._access_cache["user"] = info
    return info


def is_superuser(env: Any) -> bool:
    if getattr(env, "su", False):
        return True
    if not access_enforced(env):
        return False
    return bool(_user_info(env)["is_superuser"])


def user_group_ids(env: Any) -> list[int]:
    return list(_user_info(env)["groups"])


def check_access(env: Any, model_name: str, operation: str) -> None:
    """Raise AccessError when the user lacks *operation* on *model_name*."""
    if operation not in _PERM_FIELDS:
        raise ValueError(f"Unknown access operation {operation!r}.")
    if getattr(env, "su", False) or not access_enforced(env) or is_superuser(env):
        return
    if _has_model_perm(env, model_name, operation):
        return
    raise AccessError(
        f"You are not allowed to {operation} records of model {model_name!r}."
    )


def has_access(env: Any, model_name: str, operation: str) -> bool:
    try:
        check_access(env, model_name, operation)
        return True
    except AccessError:
        return False


def _has_model_perm(env: Any, model_name: str, operation: str) -> bool:
    group_ids = user_group_ids(env)
    if not group_ids:
        return False
    perm_field = _PERM_FIELDS[operation]
    sudo = env.sudo()
    found = sudo["core.model.access"].search(
        [
            ("model_name", "=", model_name),
            ("group_id", "in", group_ids),
            (perm_field, "=", True),
        ],
        limit=1,
    )
    return bool(found)


def default_owner_domain(env: Any) -> list[Any]:
    """Domain matching unowned records and records owned by the user or their groups."""
    return [
        "|",
        "|",
        "&",
        ("user_id", "=", None),
        ("group_id", "=", None),
        ("user_id", "=", env.uid),
        ("group_id", "in", user_group_ids(env)),
    ]


def record_access_domain(env: Any, model: Any) -> list[Any]:
    """Domain restricting records by owner, or empty when ACL is not enforced."""
    if (
        getattr(env, "su", False)
        or not access_enforced(env)
        or is_superuser(env)
        or not has_owner_fields(model)
    ):
        return []

    extra = getattr(model, "_record_access_domain", None)
    if callable(extra):
        custom = extra(env)
        if isinstance(custom, list):
            return custom

    return default_owner_domain(env)


def _has_custom_access_domain(model: Any) -> bool:
    return callable(getattr(model, "_record_access_domain", None))


def filter_readable_ids(env: Any, model: Any, ids: Iterable[int]) -> list[int]:
    """Keep the *ids* allowed by the model's ``_record_access_domain`` hook.

    Models without the hook are returned unchanged.
    """
    id_list = [int(record_id) for record_id in ids]
    if not id_list or not _has_custom_access_domain(model):
        return id_list
    domain = record_access_domain(env, model)
    if not domain:
        return id_list

    from alycante.orm.models import Recordset as RecordsetCls

    found = RecordsetCls(env.sudo(), model).search(
        and_domains(domain, [("id", "in", id_list)])
    )
    readable = set(found.ids)
    return [record_id for record_id in id_list if record_id in readable]


def _owner_user_id_missing(value: Any) -> bool:
    if value is None or value is False or value == "":
        return True
    if isinstance(value, dict):
        return value.get("id") in (None, False, "")
    return False


def resolve_create_user_id(env: Any, value: Any, *, present: bool) -> Any:
    """Return the ``user_id`` to store for a new record.

    A missing or empty value becomes the logged-in user. Superuser
    environments keep an explicit empty value so system records can stay
    unowned.
    """
    if not present:
        return env.uid
    if getattr(env, "su", False):
        return value
    if _owner_user_id_missing(value):
        return env.uid
    return value


def apply_create_defaults(env: Any, model: Any, vals: dict[str, Any]) -> None:
    """Set ``user_id`` to the creating user when omitted or empty."""
    if "user_id" not in (getattr(model, "_fields", {}) or {}):
        return
    vals["user_id"] = resolve_create_user_id(
        env,
        vals.get("user_id"),
        present="user_id" in vals,
    )


def _m2o_id(value: Any) -> int | None:
    if value is None or value is False:
        return None
    if isinstance(value, dict):
        raw = value.get("id")
        return int(raw) if raw is not None else None
    return int(value)


def eligible_group_ids(env: Any, model_name: str) -> list[int]:
    if not access_enforced(env):
        return []
    sudo = env.sudo()
    rows = sudo["core.model.access"].search(
        [("model_name", "=", model_name)],
    ).read(["group_id"])
    ids: list[int] = []
    seen: set[int] = set()
    for row in rows:
        group_id = _m2o_id(row.get("group_id"))
        if group_id is None or group_id in seen:
            continue
        seen.add(group_id)
        ids.append(group_id)
    return ids


def eligible_user_ids(env: Any, model_name: str) -> list[int]:
    if not access_enforced(env):
        return []
    group_ids = eligible_group_ids(env, model_name)
    sudo = env.sudo()
    user_ids: set[int] = set()
    if group_ids:
        groups = sudo["core.groups"].browse(group_ids)
        for row in groups.read(["users"]):
            for raw in row.get("users") or []:
                user_ids.add(int(raw) if not isinstance(raw, dict) else int(raw["id"]))
    superusers = sudo["core.users"].search([("is_superuser", "=", True)])
    user_ids.update(int(record_id) for record_id in superusers.ids)
    return sorted(user_ids)


def validate_owner_assignment(env: Any, model: Any, vals: dict[str, Any]) -> None:
    """Ensure owner fields only reference users/groups with model-level access."""
    if getattr(env, "su", False) or not access_enforced(env) or is_superuser(env):
        return
    model_name = model._name
    fields = getattr(model, "_fields", {}) or {}

    if "user_id" in vals and "user_id" in fields:
        user_id = _m2o_id(vals.get("user_id"))
        if user_id is not None and user_id not in set(eligible_user_ids(env, model_name)):
            raise ValidationError(
                f"User {user_id} has no model-level access on {model_name!r}."
            )

    if "group_id" in vals and "group_id" in fields:
        group_id = _m2o_id(vals.get("group_id"))
        if group_id is not None and group_id not in set(eligible_group_ids(env, model_name)):
            raise ValidationError(
                f"Group {group_id} has no model-level access on {model_name!r}."
            )


def _record_is_unowned(row: dict[str, Any]) -> bool:
    return _m2o_id(row.get("user_id")) is None and _m2o_id(row.get("group_id")) is None


def _record_is_owned_by(row: dict[str, Any], env: Any) -> bool:
    user_id = _m2o_id(row.get("user_id"))
    if user_id is not None and user_id == env.uid:
        return True
    group_id = _m2o_id(row.get("group_id"))
    return group_id is not None and group_id in set(user_group_ids(env))


def _owner_rows(recordset: Any) -> list[dict[str, Any]]:
    from alycante.orm.models import Recordset as RecordsetCls

    env = recordset.env
    sudo_set = RecordsetCls(env.sudo(), recordset._model, recordset._ids)
    return sudo_set.read(["user_id", "group_id"])


def check_record_operation(
    recordset: Any,
    operation: str,
    vals: dict[str, Any] | None = None,
) -> None:
    """Enforce model + record ACL for create/write/unlink."""
    env = recordset.env
    model = recordset._model
    model_name = model._name

    if operation == "read":
        check_access(env, model_name, "read")
        return

    if getattr(env, "su", False) or not access_enforced(env) or is_superuser(env):
        return

    extra_check = getattr(model, "_check_access", None)
    if callable(extra_check) and extra_check(recordset, operation, vals) is True:
        return

    if operation == "create":
        check_access(env, model_name, "create")
        return

    model_allowed = has_access(env, model_name, operation)
    if not has_owner_fields(model):
        if not model_allowed:
            raise AccessError(
                f"You are not allowed to {operation} records of model {model_name!r}."
            )
        return

    if not recordset._ids:
        if not model_allowed:
            raise AccessError(
                f"You are not allowed to {operation} records of model {model_name!r}."
            )
        return

    for row in _owner_rows(recordset):
        if _record_is_owned_by(row, env):
            continue
        if _record_is_unowned(row) and model_allowed:
            continue
        raise AccessError(
            f"You are not allowed to {operation} records of model {model_name!r}."
        )


def assert_records_readable(recordset: Any) -> None:
    """Raise AccessError if any record is outside the model's access domain."""
    env = recordset.env
    model = recordset._model
    if (
        getattr(env, "su", False)
        or not access_enforced(env)
        or is_superuser(env)
        or not recordset._ids
        or not has_owner_fields(model)
        or not record_access_domain(env, model)
    ):
        return

    if _has_custom_access_domain(model):
        from alycante.orm.models import Recordset as RecordsetCls

        readable = set(filter_readable_ids(env, model, recordset._ids))
        hidden = [
            record_id for record_id in recordset._ids if record_id not in readable
        ]
        # Ids that no longer exist are simply absent from read() results.
        if hidden and RecordsetCls(env.sudo(), model, hidden).exists():
            raise AccessError(
                f"You are not allowed to read records of model {model._name!r}."
            )
        return

    for row in _owner_rows(recordset):
        if _record_is_unowned(row) or _record_is_owned_by(row, env):
            continue
        raise AccessError(
            f"You are not allowed to read records of model {model._name!r}."
        )


__all__ = [
    "OWNER_FIELDS",
    "access_enforced",
    "and_domains",
    "apply_create_defaults",
    "assert_records_readable",
    "check_access",
    "check_record_operation",
    "default_owner_domain",
    "eligible_group_ids",
    "eligible_user_ids",
    "filter_readable_ids",
    "has_access",
    "has_owner_fields",
    "is_superuser",
    "record_access_domain",
    "resolve_create_user_id",
    "user_group_ids",
    "validate_owner_assignment",
]
