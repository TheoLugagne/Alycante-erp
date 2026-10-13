"""Tests for model-level and record-level access control."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.sessions.backends.signed_cookies import SessionStore
from rest_framework import status
from rest_framework.test import APIRequestFactory

from alycante.exceptions import AccessError, ValidationError
from alycante.http.auth import login_user
from alycante.http.pages import PageDefinition
from alycante.http.views import (
    ModelDetailView,
    ModelListCreateView,
    PageListView,
    _allowed_page_ids,
    _filter_menu_tree,
    _page_payload_for_env,
    _with_owner_read_fields,
)
from alycante.orm.fields_relational import Many2One
from alycante.orm.access import (
    apply_create_defaults,
    check_access,
    check_record_operation,
    record_access_domain,
    validate_owner_assignment,
)
from alycante.orm.environments import Environment
from alycante.orm.models import Model, ModelRegistry, Recordset
from alycante.orm import fields


def _domain_matches(row: dict[str, Any], domain: list[Any]) -> bool:
    for term in domain:
        if not isinstance(term, (list, tuple)) or len(term) != 3:
            continue
        field, operator, value = term
        current = row.get(field)
        if operator == "=" and current != value:
            return False
        if operator == "in" and current not in value:
            return False
    return True


def _acl_env(
    *,
    uid: int = 2,
    su: bool = False,
    superuser: bool = False,
    groups: list[int] | None = None,
    access_rows: list[dict[str, Any]] | None = None,
) -> MagicMock:
    env = MagicMock()
    env.su = su
    env.uid = uid
    env.registry = {
        "core.model.access": object(),
        "core.users": object(),
        "core.groups": object(),
    }
    env._access_cache = {
        "user": {
            "exists": True,
            "is_superuser": superuser,
            "groups": list(groups if groups is not None else [2]),
        }
    }

    rows = list(access_rows or [])
    access_model = MagicMock()

    def search(domain: list[Any], limit: int | None = 1) -> MagicMock:
        matched = [row for row in rows if _domain_matches(row, domain)]
        if limit is not None:
            matched = matched[:limit]
        found = MagicMock()
        found.__bool__.return_value = bool(matched)
        found.read.return_value = matched
        found.ids = [int(row.get("id", index + 1)) for index, row in enumerate(matched)]
        return found

    access_model.search.side_effect = search

    groups_model = MagicMock()

    def browse_groups(ids: Any) -> MagicMock:
        id_list = ids if isinstance(ids, (list, tuple)) else [ids]
        result = MagicMock()
        result.read.return_value = [
            {"id": int(group_id), "users": [uid]} for group_id in id_list
        ]
        return result

    groups_model.browse.side_effect = browse_groups

    users_model = MagicMock()
    empty = MagicMock()
    empty.ids = []
    users_model.search.return_value = empty

    def getitem(name: str) -> MagicMock:
        if name == "core.model.access":
            return access_model
        if name == "core.groups":
            return groups_model
        if name == "core.users":
            return users_model
        return MagicMock()

    sudo = MagicMock()
    sudo.su = True
    sudo.uid = uid
    sudo.registry = env.registry
    sudo.__getitem__.side_effect = getitem
    env.sudo.return_value = sudo
    env.__getitem__.side_effect = getitem
    return env


def _internal_read_env(**kwargs: Any) -> MagicMock:
    return _acl_env(
        access_rows=[
            {
                "id": 1,
                "model_name": "demo.contact",
                "group_id": 2,
                "perm_read": True,
                "perm_write": False,
                "perm_create": False,
                "perm_unlink": False,
            }
        ],
        **kwargs,
    )


def _recordset(env: MagicMock, *, ids: tuple[int, ...] = (10,)) -> MagicMock:
    recordset = MagicMock()
    recordset.env = env
    recordset._model = MagicMock()
    recordset._model._name = "demo.contact"
    recordset._model._fields = {"user_id": object(), "group_id": object()}
    recordset._ids = ids
    return recordset


def _attach_session(request: Any, user_id: int = 2) -> None:
    request.session = SessionStore()
    login_user(request, user_id)


def _auth_users_model() -> MagicMock:
    user = MagicMock()
    user.exists.return_value = user
    user.read.return_value = [{"is_active": True}]
    users = MagicMock()
    users.browse.return_value = user
    return users


INTERNAL_CONTACT_ACL = [
    {
        "id": 1,
        "model_name": "demo.contact",
        "group_id": 2,
        "perm_read": True,
        "perm_write": False,
        "perm_create": False,
        "perm_unlink": False,
    }
]


def test_with_user_disables_sudo_and_shares_cache() -> None:
    cr = MagicMock()
    env = Environment(cr, uid=1, su=True)
    scoped = env.with_user(5)
    assert scoped.uid == 5
    assert scoped.su is False
    assert scoped.cache is env.cache
    assert scoped.cr is cr


def test_sudo_keeps_uid_and_bypasses_acl() -> None:
    env = Environment(MagicMock(), uid=2, su=False)
    sudo = env.sudo()
    assert sudo.uid == 2
    assert sudo.su is True
    assert sudo.cache is env.cache
    check_access(sudo, "demo.contact", "write")


def test_superuser_is_allowed() -> None:
    env = _acl_env(superuser=True, access_rows=[])
    check_access(env, "demo.contact", "create")
    check_access(env, "core.users", "unlink")


def test_internal_read_ok_write_create_unlink_denied() -> None:
    env = _internal_read_env()
    check_access(env, "demo.contact", "read")
    with pytest.raises(AccessError):
        check_access(env, "demo.contact", "write")
    with pytest.raises(AccessError):
        check_access(env, "demo.contact", "create")
    with pytest.raises(AccessError):
        check_access(env, "demo.contact", "unlink")


def test_ungrouped_user_is_denied() -> None:
    env = _acl_env(groups=[], access_rows=INTERNAL_CONTACT_ACL)
    with pytest.raises(AccessError):
        check_access(env, "demo.contact", "read")


def test_search_without_read_raises() -> None:
    env = _acl_env(access_rows=[])
    with pytest.raises(AccessError, match="read"):
        check_access(env, "demo.contact", "read")


def test_record_access_domain_for_internal_user() -> None:
    env = _internal_read_env()
    model = MagicMock()
    model._fields = {"user_id": object(), "group_id": object()}
    assert record_access_domain(env, model) == [
        "|",
        "|",
        "&",
        ("user_id", "=", None),
        ("group_id", "=", None),
        ("user_id", "=", 2),
        ("group_id", "in", [2]),
    ]


def test_internal_owner_can_write_and_unlink() -> None:
    env = _internal_read_env()
    recordset = _recordset(env)
    with patch(
        "alycante.orm.access._owner_rows",
        return_value=[{"id": 10, "user_id": 2, "group_id": None}],
    ):
        check_record_operation(recordset, "write")
        check_record_operation(recordset, "unlink")


def test_internal_cannot_write_someone_elses_record() -> None:
    env = _internal_read_env()
    recordset = _recordset(env)
    with patch(
        "alycante.orm.access._owner_rows",
        return_value=[{"id": 10, "user_id": 9, "group_id": None}],
    ):
        with pytest.raises(AccessError):
            check_record_operation(recordset, "write")


def test_unowned_records_follow_model_acl() -> None:
    env = _internal_read_env()
    recordset = _recordset(env)
    with patch(
        "alycante.orm.access._owner_rows",
        return_value=[{"id": 10, "user_id": None, "group_id": None}],
    ):
        with pytest.raises(AccessError):
            check_record_operation(recordset, "write")

    admin = _acl_env(
        uid=1,
        groups=[1],
        access_rows=[
            {
                "id": 1,
                "model_name": "demo.contact",
                "group_id": 1,
                "perm_read": True,
                "perm_write": True,
                "perm_create": True,
                "perm_unlink": True,
            }
        ],
    )
    admin_set = _recordset(admin)
    with patch(
        "alycante.orm.access._owner_rows",
        return_value=[{"id": 10, "user_id": None, "group_id": None}],
    ):
        check_record_operation(admin_set, "write")


def test_owner_assignment_requires_model_acl() -> None:
    env = _internal_read_env()
    model = MagicMock()
    model._name = "demo.contact"
    model._fields = {"user_id": object(), "group_id": object()}

    validate_owner_assignment(env, model, {"user_id": 2})
    validate_owner_assignment(env, model, {"group_id": 2})
    with pytest.raises(ValidationError):
        validate_owner_assignment(env, model, {"user_id": 99})
    with pytest.raises(ValidationError):
        validate_owner_assignment(env, model, {"group_id": 99})


def test_create_defaults_user_id_to_env_uid() -> None:
    env = MagicMock()
    env.uid = 7
    env.su = False
    model = MagicMock()
    model._fields = {"user_id": object(), "group_id": object()}
    vals: dict[str, Any] = {"name": "Owned"}
    apply_create_defaults(env, model, vals)
    assert vals["user_id"] == 7

    explicit = {"name": "Assigned", "user_id": 3}
    apply_create_defaults(env, model, explicit)
    assert explicit["user_id"] == 3

    empty = {"name": "Blank", "user_id": None}
    apply_create_defaults(env, model, empty)
    assert empty["user_id"] == 7

    env.su = True
    shared = {"name": "Shared", "user_id": None}
    apply_create_defaults(env, model, shared)
    assert shared["user_id"] is None


def test_create_command_sets_default_user_id() -> None:
    from alycante.orm.commands import create as create_command

    reg = ModelRegistry()

    class Note(Model):
        _name = "test.note"
        _registry = reg
        _addon = "test"
        name = fields.Char()

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, int]:
            return {"id": 11}

        def fetchall(self) -> list[dict[str, Any]]:
            return []

    env = MagicMock()
    env.uid = 4
    env.su = False
    env.registry = reg
    env._access_cache = {}
    env.cr.cursor.return_value.__enter__.return_value = MockCursor()

    created = create_command(Recordset(env, Note), {"name": "Mine"})
    assert created.ids == (11,)
    insert = next(query for query, _params in executed if "INSERT" in query)
    assert '"user_id"' in insert
    params = next(params for query, params in executed if "INSERT" in query)
    assert 4 in params


class DemoContactListView(ModelListCreateView):
    model_name = "demo.contact"


def test_http_returns_401_without_session() -> None:
    request = APIRequestFactory().get("/api/demo/contacts/")
    request.session = SessionStore()
    response = DemoContactListView.as_view()(request)
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_http_returns_403_for_internal_create_on_unowned_model() -> None:
    request = APIRequestFactory().post(
        "/api/demo/contacts/",
        {"name": "Blocked"},
        format="json",
    )
    _attach_session(request)

    users = _auth_users_model()
    contacts = MagicMock()
    contacts.create.side_effect = AccessError(
        "You are not allowed to create records of model 'demo.contact'."
    )
    env = MagicMock()
    env.sudo.return_value = env
    env.__getitem__.side_effect = lambda name: users if name == "core.users" else contacts

    with patch("alycante.http.views.get_env", return_value=env):
        response = DemoContactListView.as_view()(request)

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_pages_hide_core_users_for_internal_and_keep_login_public() -> None:
    login = PageDefinition(
        page_id="core.auth.login",
        addon="core",
        type="form",
        path="/login",
        name="Login",
    )
    users = PageDefinition(
        page_id="core.users.list",
        addon="core",
        type="list",
        path="/users",
        name="Users",
        model="core.users",
        create=True,
        delete=True,
    )
    contacts = PageDefinition(
        page_id="demo.contact.list",
        addon="demo",
        type="list",
        path="/contacts",
        name="Contacts",
        model="demo.contact",
        create=True,
        delete=True,
    )
    env = _internal_read_env()

    assert _page_payload_for_env(login, env, authenticated=False)["page_id"] == "core.auth.login"
    assert _page_payload_for_env(users, env, authenticated=False) is None
    assert _page_payload_for_env(contacts, env, authenticated=False) is None

    with patch("alycante.orm.access.has_access", side_effect=lambda _env, model, op: model == "demo.contact" and op == "read"):
        assert _page_payload_for_env(users, env, authenticated=True) is None
        contact_payload = _page_payload_for_env(contacts, env, authenticated=True)
        assert contact_payload is not None
        assert contact_payload["create"] is False
        assert contact_payload["write"] is False
        assert contact_payload["delete"] is False
        assert "user_id" not in contact_payload.get("fields", [])
        assert "group_id" not in contact_payload.get("fields", [])

    contact_form = PageDefinition(
        page_id="demo.contact.form",
        addon="demo",
        type="form",
        path="/contacts/:id",
        name="Contact",
        model="demo.contact",
        fields=["name", "email"],
    )
    with patch("alycante.orm.access.has_access", side_effect=lambda _env, model, op: model == "demo.contact"):
        form_payload = _page_payload_for_env(contact_form, env, authenticated=True)
        assert form_payload is not None
        assert "user_id" in form_payload["fields"]
        assert "group_id" in form_payload["fields"]


def test_applications_menu_hidden_without_core_module_read() -> None:
    modules = PageDefinition(
        page_id="core.modules.list",
        addon="core",
        type="list",
        path="/core/modules",
        name="Modules List",
        model="core.module",
    )
    parameters = PageDefinition(
        page_id="core.parameters",
        addon="core",
        type="form",
        path="/core/parameters/:id",
        name="Parameters",
        model="core.parameters",
    )
    env = _internal_read_env()
    registry = MagicMock()
    registry.items.return_value = [modules, parameters]

    with patch("alycante.http.pages.page_registry", registry):
        with patch(
            "alycante.orm.access.has_access",
            side_effect=lambda _env, model, op: model == "core.parameters" and op == "read",
        ):
            allowed = _allowed_page_ids(env)

    assert "core.modules.list" not in allowed
    assert "core.parameters" in allowed

    tree = [
        {
            "entry_id": "core.modules",
            "name": "Applications",
            "page_id": "core.modules.list",
            "children": [],
        },
        {
            "entry_id": "core.menu",
            "name": "Parameters",
            "page_id": "core.parameters",
            "children": [],
        },
    ]
    filtered = _filter_menu_tree(tree, allowed)
    assert [node["entry_id"] for node in filtered] == ["core.menu"]


def test_modules_pages_hidden_without_core_module_read() -> None:
    modules_list = PageDefinition(
        page_id="core.modules.list",
        addon="core",
        type="list",
        path="/core/modules",
        name="Modules List",
        model="core.module",
    )
    module_form = PageDefinition(
        page_id="core.module.form",
        addon="core",
        type="form",
        path="/core/modules/:slug",
        name="Module Form",
        model="core.module",
    )
    env = _internal_read_env()

    with patch("alycante.orm.access.has_access", return_value=False):
        assert _page_payload_for_env(modules_list, env, authenticated=True) is None
        assert _page_payload_for_env(module_form, env, authenticated=True) is None

    with patch(
        "alycante.orm.access.has_access",
        side_effect=lambda _env, model, op: model == "core.module" and op == "read",
    ):
        list_payload = _page_payload_for_env(modules_list, env, authenticated=True)
        form_payload = _page_payload_for_env(module_form, env, authenticated=True)

    assert list_payload is not None
    assert list_payload["page_id"] == "core.modules.list"
    assert form_payload is not None
    assert form_payload["page_id"] == "core.module.form"


def test_menus_prune_pages_without_read() -> None:
    tree = [
        {
            "entry_id": "root",
            "name": "Root",
            "page_id": None,
            "children": [
                {"entry_id": "users", "name": "Users", "page_id": "core.users.list", "children": []},
                {"entry_id": "contacts", "name": "Contacts", "page_id": "demo.contact.list", "children": []},
            ],
        }
    ]
    filtered = _filter_menu_tree(tree, {"demo.contact.list"})
    assert len(filtered) == 1
    assert [child["page_id"] for child in filtered[0]["children"]] == ["demo.contact.list"]


def test_page_list_view_public_pages_only_without_session() -> None:
    request = APIRequestFactory().get("/api/pages/")
    request.session = SessionStore()
    login = PageDefinition(
        page_id="core.auth.login",
        addon="core",
        type="form",
        path="/login",
        name="Login",
    )
    users = PageDefinition(
        page_id="core.users.list",
        addon="core",
        type="list",
        path="/users",
        name="Users",
        model="core.users",
    )
    registry = MagicMock()
    registry.items.return_value = [login, users]
    env = MagicMock()
    env.su = True
    env.registry = {}

    with (
        patch("alycante.http.pages.page_registry", registry),
        patch("alycante.http.views.get_env", return_value=env),
        patch("alycante.http.views.get_request_uid", return_value=None),
    ):
        response = PageListView.as_view()(request)

    assert response.status_code == status.HTTP_200_OK
    assert [page["page_id"] for page in response.data] == ["core.auth.login"]


def test_with_owner_read_fields_appends_missing_owner_fks() -> None:
    model = MagicMock()
    model._fields = {"name": object(), "user_id": object(), "group_id": object()}

    assert _with_owner_read_fields(["name", "email"], model) == [
        "name",
        "email",
        "user_id",
        "group_id",
    ]
    assert _with_owner_read_fields(["name", "user_id", "group_id"], model) == [
        "name",
        "user_id",
        "group_id",
    ]


def test_detail_read_includes_owner_fields_omitted_from_page() -> None:
    class ContactDetailView(ModelDetailView):
        model_name = "demo.contact"
        fields = ["name", "email"]

    record = MagicMock()
    record._model._fields = {
        "name": object(),
        "email": object(),
        "user_id": object(),
        "group_id": object(),
    }
    record.read.return_value = [
        {
            "id": 10,
            "name": "Ada",
            "email": "ada@example.com",
            "user_id": {"id": 2, "display_name": "Ada"},
            "group_id": {"id": 3, "display_name": "Internal"},
        }
    ]

    payload = ContactDetailView()._read_record(record)

    record.read.assert_called_once_with(
        ["name", "email", "user_id", "group_id"],
        expand_relational=True,
    )
    assert payload["user_id"]["id"] == 2
    assert payload["group_id"]["id"] == 3


def test_many2one_convert_accepts_expanded_relational_payload() -> None:
    field = Many2One("core.users")
    assert field.convert({"id": 7, "display_name": "Ada"}) == 7
    assert field.convert(None) is None
    assert field.convert(False) is None
    assert field.convert(4) == 4
