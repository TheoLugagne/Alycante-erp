"""Require workspace ownership to read or mutate documents and related records."""

from __future__ import annotations

from typing import Any

from alycante.exceptions import AccessError
from alycante.i18n import _
from alycante.orm.access import (
    _m2o_id,
    _record_is_owned_by,
    access_enforced,
    default_owner_domain,
    is_superuser,
    user_group_ids,
)

SCOPED_MODELS = frozenset(
    {
        "document.document",
        "workspace.embedded.database",
        "workspace.link",
        "workspace.property.definition",
        "workspace.property.value",
        "workspace.template",
        "workspace.workspace",
    }
)


def readable_workspace_ids(env: Any) -> list[int]:
    """Return ids of workspaces owned by the user or by one of their groups."""
    found = env.sudo()["workspace.workspace"].search(
        [
            "|",
            ("user_id", "=", env.uid),
            ("group_id", "in", user_group_ids(env)),
        ]
    )
    return list(found.ids)


def _global_template_document_ids(env: Any) -> list[int]:
    rows = env.sudo()["workspace.template"].search([("is_global", "=", True)]).read(
        ["source_document_id"]
    )
    ids = {_m2o_id(row.get("source_document_id")) for row in rows}
    return sorted(record_id for record_id in ids if record_id is not None)


def document_access_domain(env: Any) -> list[Any]:
    """Domain of the documents readable by the user.

    Workspace pages follow their workspace, standalone documents follow the
    default owner rule, and sources of global templates are public.
    """
    return [
        "|",
        "|",
        ("workspace_id", "in", readable_workspace_ids(env)),
        ("id", "in", _global_template_document_ids(env)),
        "&",
        ("workspace_id", "=", None),
        *default_owner_domain(env),
    ]


def readable_document_ids(env: Any) -> list[int]:
    found = env.sudo()["document.document"].search(document_access_domain(env))
    return list(found.ids)


def workspace_access_domain(env: Any, model_name: str) -> list[Any]:
    """Return the read domain of a workspace-scoped model.

    Only called for users subject to record rules (see ``record_access_domain``).
    """
    if model_name == "document.document":
        return document_access_domain(env)
    if model_name == "workspace.workspace":
        return [("id", "in", readable_workspace_ids(env))]
    if model_name == "workspace.property.definition":
        return [("workspace_id", "in", readable_workspace_ids(env))]
    if model_name == "workspace.template":
        return [
            "|",
            ("is_global", "=", True),
            ("workspace_id", "in", readable_workspace_ids(env)),
        ]
    if model_name in {"workspace.property.value", "workspace.embedded.database"}:
        return [("document_id", "in", readable_document_ids(env))]
    if model_name == "workspace.link":
        document_ids = readable_document_ids(env)
        return [
            "&",
            ("source_id", "in", document_ids),
            ("target_id", "in", document_ids),
        ]
    raise ValueError(f"No workspace access domain for model {model_name!r}.")


def can_manage_workspace(env: Any, workspace_id: Any) -> bool:
    """Return whether the connected user can mutate records in *workspace_id*."""
    wid = _m2o_id(workspace_id)
    if wid is None:
        return False
    if getattr(env, "su", False) or not access_enforced(env) or is_superuser(env):
        return True

    workspace = env.sudo()["workspace.workspace"].browse(wid).exists()
    if not workspace:
        return False
    rows = workspace.read(["user_id", "group_id"])
    if not rows:
        return False
    return _record_is_owned_by(rows[0], env)


def assert_can_manage_workspace(env: Any, workspace_id: Any) -> None:
    if can_manage_workspace(env, workspace_id):
        return
    raise AccessError(_("You are not allowed to modify this workspace."))


def _document_workspace_ids(env: Any, document_ids: list[int]) -> list[int | None]:
    if not document_ids:
        return []
    rows = env.sudo()["document.document"].browse(document_ids).read(["workspace_id"])
    return [_m2o_id(row.get("workspace_id")) for row in rows]


def _ids_from_m2o_field(
    env: Any,
    *,
    model_name: str,
    ids: tuple[int, ...],
    field: str,
    vals: dict[str, Any] | None,
) -> list[int | None]:
    result: list[int | None] = []
    if ids:
        rows = env.sudo()[model_name].browse(ids).read([field])
        result.extend(_m2o_id(row.get(field)) for row in rows)
    if vals is not None and (field in vals or not ids):
        result.append(_m2o_id(vals.get(field)))
    return result


def _document_ids_from_field(
    env: Any,
    *,
    model_name: str,
    ids: tuple[int, ...],
    field: str,
    vals: dict[str, Any] | None,
) -> list[int]:
    document_ids: list[int] = []
    if ids:
        rows = env.sudo()[model_name].browse(ids).read([field])
        for row in rows:
            document_id = _m2o_id(row.get(field))
            if document_id is not None:
                document_ids.append(document_id)
    if vals is not None and (field in vals or not ids):
        document_id = _m2o_id(vals.get(field))
        if document_id is not None:
            document_ids.append(document_id)
    return document_ids


def workspace_ids_for(recordset: Any, vals: dict[str, Any] | None) -> list[int | None]:
    env = recordset.env
    model_name = recordset._model._name
    ids = tuple(recordset._ids or ())

    if model_name == "workspace.workspace":
        return [int(record_id) for record_id in ids]

    if model_name in {"document.document", "workspace.property.definition", "workspace.template"}:
        return _ids_from_m2o_field(
            env,
            model_name=model_name,
            ids=ids,
            field="workspace_id",
            vals=vals,
        )

    if model_name in {"workspace.property.value", "workspace.embedded.database"}:
        return _document_workspace_ids(
            env,
            _document_ids_from_field(
                env,
                model_name=model_name,
                ids=ids,
                field="document_id",
                vals=vals,
            ),
        )

    if model_name == "workspace.link":
        document_ids: list[int] = []
        for field in ("source_id", "target_id"):
            document_ids.extend(
                _document_ids_from_field(
                    env,
                    model_name=model_name,
                    ids=ids,
                    field=field,
                    vals=vals,
                )
            )
        return _document_workspace_ids(env, document_ids)

    return []


def enforce_workspace_scope(
    recordset: Any,
    operation: str,
    vals: dict[str, Any] | None,
) -> bool:
    """Return True when workspace ownership fully allows *operation*.

    Raises AccessError when the user cannot manage a related workspace.
    Returns False when the record is not attached to a workspace so default ACL applies.
    """
    if recordset._model._name not in SCOPED_MODELS:
        return False
    if operation not in {"create", "write", "unlink"}:
        return False

    workspace_ids = workspace_ids_for(recordset, vals)
    if not workspace_ids:
        return False

    concrete = [workspace_id for workspace_id in workspace_ids if workspace_id is not None]
    if not concrete:
        return False

    env = recordset.env
    for workspace_id in set(concrete):
        assert_can_manage_workspace(env, workspace_id)

    if None in workspace_ids:
        return False
    return True


class WorkspaceScopedAccess:
    """Mixin that gates every operation on parent workspace ownership."""

    @classmethod
    def _record_access_domain(cls, env: Any) -> list[Any]:
        return workspace_access_domain(env, cls._name)

    @classmethod
    def _check_access(
        cls,
        recordset: Any,
        operation: str,
        vals: dict[str, Any] | None = None,
    ) -> bool:
        return enforce_workspace_scope(recordset, operation, vals)
