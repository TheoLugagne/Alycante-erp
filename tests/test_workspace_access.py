"""Tests for workspace ownership checks on mutating documents and related records."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.addons.workspace.access import (
    can_manage_workspace,
    enforce_workspace_scope,
)
from alycante.exceptions import AccessError
from alycante.orm.access import check_record_operation


def _workspace_env(
    *,
    uid: int = 2,
    workspace_owner: int | None = 2,
    workspace_group: int | None = None,
    groups: list[int] | None = None,
    superuser: bool = False,
    su: bool = False,
    documents: dict[int, dict[str, Any]] | None = None,
) -> MagicMock:
    env = MagicMock()
    env.su = su
    env.uid = uid
    env.registry = {
        "core.model.access": object(),
        "core.users": object(),
        "core.groups": object(),
        "workspace.workspace": object(),
        "document.document": object(),
    }
    env._access_cache = {
        "user": {
            "exists": True,
            "is_superuser": superuser,
            "groups": list(groups if groups is not None else [2]),
        }
    }

    workspace = MagicMock()
    workspace.exists.return_value = workspace
    workspace.read.return_value = [
        {"user_id": workspace_owner, "group_id": workspace_group}
    ]

    document_rows = documents or {}

    def browse_documents(ids: Any) -> MagicMock:
        id_list = ids if isinstance(ids, (list, tuple)) else [ids]
        found = MagicMock()
        found.read.return_value = [
            {"id": int(record_id), "workspace_id": document_rows.get(int(record_id), {}).get("workspace_id")}
            for record_id in id_list
        ]
        return found

    def getitem(name: str) -> MagicMock:
        model = MagicMock()
        if name == "workspace.workspace":
            model.browse.return_value = workspace
            return model
        if name == "document.document":
            model.browse.side_effect = browse_documents
            return model
        return model

    sudo = MagicMock()
    sudo.su = True
    sudo.uid = uid
    sudo.registry = env.registry
    sudo.__getitem__.side_effect = getitem
    env.sudo.return_value = sudo
    env.__getitem__.side_effect = getitem
    return env


def _recordset(env: MagicMock, model_name: str, ids: tuple[int, ...] = ()) -> MagicMock:
    recordset = MagicMock()
    recordset.env = env
    recordset._model = MagicMock()
    recordset._model._name = model_name
    recordset._model._fields = {"user_id": object(), "group_id": object()}
    recordset._model._check_access = (
        lambda current, operation, vals=None: enforce_workspace_scope(current, operation, vals)
    )
    recordset._ids = ids
    return recordset


def test_owner_can_manage_workspace() -> None:
    env = _workspace_env(uid=2, workspace_owner=2)
    assert can_manage_workspace(env, 1) is True


def test_other_user_cannot_manage_workspace() -> None:
    env = _workspace_env(uid=2, workspace_owner=9)
    assert can_manage_workspace(env, 1) is False


def test_group_member_can_manage_workspace() -> None:
    env = _workspace_env(uid=2, workspace_owner=None, workspace_group=4, groups=[2, 4])
    assert can_manage_workspace(env, 1) is True


def test_superuser_can_manage_any_workspace() -> None:
    env = _workspace_env(uid=2, workspace_owner=9, superuser=True)
    assert can_manage_workspace(env, 1) is True


def test_owner_can_create_document_without_model_create() -> None:
    env = _workspace_env(uid=2, workspace_owner=2)
    recordset = _recordset(env, "document.document")
    check_record_operation(recordset, "create", vals={"workspace_id": 1})


def test_non_owner_cannot_create_document_in_workspace() -> None:
    env = _workspace_env(uid=2, workspace_owner=9)
    recordset = _recordset(env, "document.document")
    with pytest.raises(AccessError, match="modify this workspace"):
        check_record_operation(recordset, "create", vals={"workspace_id": 1})


def test_non_owner_cannot_write_document_even_if_record_owner() -> None:
    env = _workspace_env(
        uid=2,
        workspace_owner=9,
        documents={10: {"workspace_id": 1}},
    )
    recordset = _recordset(env, "document.document", ids=(10,))
    with pytest.raises(AccessError, match="modify this workspace"):
        check_record_operation(recordset, "write", vals={"name": "Nope"})


def test_owner_can_write_any_document_in_workspace() -> None:
    env = _workspace_env(
        uid=2,
        workspace_owner=2,
        documents={10: {"workspace_id": 1}},
    )
    recordset = _recordset(env, "document.document", ids=(10,))
    check_record_operation(recordset, "write", vals={"name": "Updated"})
    check_record_operation(recordset, "unlink")


def test_standalone_document_is_not_workspace_scoped() -> None:
    env = _workspace_env(uid=2, workspace_owner=2)
    recordset = _recordset(env, "document.document")
    assert enforce_workspace_scope(recordset, "create", {"name": "Loose page"}) is False


def test_property_value_create_requires_workspace_owner() -> None:
    env = _workspace_env(
        uid=2,
        workspace_owner=9,
        documents={5: {"workspace_id": 1}},
    )
    recordset = _recordset(env, "workspace.property.value")
    with pytest.raises(AccessError, match="modify this workspace"):
        check_record_operation(
            recordset,
            "create",
            vals={"document_id": 5, "property_id": 3, "value_text": "x"},
        )


def test_global_template_is_not_workspace_scoped() -> None:
    env = _workspace_env(uid=2, workspace_owner=2)
    recordset = _recordset(env, "workspace.template")
    assert enforce_workspace_scope(recordset, "create", {"is_global": True, "workspace_id": None}) is False


def test_internal_user_can_read_workspace_records_they_do_not_own() -> None:
    from alycante.addons.workspace.access import WorkspaceScopedAccess
    from alycante.orm.access import assert_records_readable, record_access_domain

    env = _workspace_env(uid=2, workspace_owner=9)
    model = type(
        "Workspace",
        (WorkspaceScopedAccess,),
        {"_name": "workspace.workspace", "_fields": {"user_id": object(), "group_id": object()}},
    )
    assert record_access_domain(env, model) == []

    recordset = _recordset(env, "workspace.workspace", ids=(1,))
    recordset._model = model
    assert_records_readable(recordset)
    check_record_operation(recordset, "read")
