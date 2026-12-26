"""Read isolation of documents and workspaces between non-superusers.

The real addon models run on an in-memory SQLite database so that domains,
reads, and relational expansion are exercised as SQL.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from types import SimpleNamespace
from typing import Any, Iterator

import pytest

from alycante.exceptions import AccessError
from alycante.modules.registry import _purge_addon_modules, load_addon
from alycante.orm.commands import Command
from alycante.orm.environments import Environment
from alycante.orm.models import Model, ModelRegistry
from alycante.orm.tables import init_registry

ADDONS = ("core", "document", "workspace", "project", "project_workspace")


class _SqliteCursor:
    def __init__(self, cursor: sqlite3.Cursor) -> None:
        self._cursor = cursor

    def __enter__(self) -> "_SqliteCursor":
        return self

    def __exit__(self, *exc: Any) -> None:
        self._cursor.close()

    def execute(self, query: str, params: Any = None) -> None:
        query = query.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY")
        values = [
            value.isoformat() if isinstance(value, datetime) else value
            for value in params or ()
        ]
        self._cursor.execute(query.replace("%s", "?"), values)

    def fetchone(self) -> dict[str, Any] | None:
        row = self._cursor.fetchone()
        return dict(row) if row is not None else None

    def fetchall(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self._cursor.fetchall()]


class _SqliteConnection:
    def __init__(self) -> None:
        self._conn = sqlite3.connect(":memory:")
        self._conn.row_factory = sqlite3.Row

    def cursor(self) -> _SqliteCursor:
        return _SqliteCursor(self._conn.cursor())

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()


@pytest.fixture
def db(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DB_NAME", "testdb")
    registry = ModelRegistry()
    previous_registry = Model._registry
    for addon in ADDONS:
        _purge_addon_modules(addon)
    loaded: set[str] = set()
    for addon in ADDONS:
        load_addon(addon, registry, load_http=False, _loaded=loaded)
    Model._registry = registry

    cr = _SqliteConnection()
    init_registry(registry, cr)
    root = Environment(cr, uid=1, registry=registry, su=True)

    internal = root["core.groups"].create({"name": "Internal"}).id
    team = root["core.groups"].create({"name": "Team"}).id
    users = {}
    for name, groups in (
        ("admin", []),
        ("alice", [internal, team]),
        ("bob", [internal]),
        ("carol", [internal, team]),
    ):
        users[name] = root["core.users"].create(
            {
                "name": name,
                "email": f"{name}@example.com",
                "password": "secret123",
                "is_active": True,
                "is_superuser": name == "admin",
                "groups": groups,
            }
        ).id
    with cr.cursor() as cursor:
        for model_name in registry._models:
            cursor.execute(
                'INSERT INTO "core_model_access" ("name", "model_name", "model_id", "group_id", '
                '"perm_read", "perm_write", "perm_create", "perm_unlink") '
                "VALUES (%s, %s, 1, %s, %s, %s, %s, %s)",
                [model_name, model_name, internal, True, False, False, False],
            )

    def env(name: str) -> Environment:
        # A request never shares the field cache of another user.
        return Environment(cr, uid=users[name], registry=registry)

    def make(model: str, owner: str | None, **vals: Any) -> int:
        vals["user_id"] = users[owner] if owner else None
        return root[model].create(vals).id

    try:
        yield SimpleNamespace(
            env=env, make=make, root=root, users=users, team=team, internal=internal
        )
    finally:
        Model._registry = previous_registry
        for addon in ADDONS:
            _purge_addon_modules(addon)


def _doc(db: SimpleNamespace, owner: str | None, name: str = "Secret", **vals: Any) -> int:
    return db.make(
        "document.document",
        owner,
        name=name,
        content_type="markdown",
        content_markdown="private body",
        **vals,
    )


def _can_read(env: Environment, model: str, record_id: int) -> bool:
    """Assert that search, exists, and read agree, then return their answer."""
    records = env[model]
    searched = record_id in records.search([]).ids
    assert bool(records.browse(record_id).exists()) is searched
    try:
        records.browse(record_id).read(["id"])
        readable = True
    except AccessError:
        readable = False
    assert readable is searched
    return searched


def test_standalone_document_is_private_to_its_owner(db: SimpleNamespace) -> None:
    doc = _doc(db, "alice")
    assert _can_read(db.env("alice"), "document.document", doc)
    assert not _can_read(db.env("bob"), "document.document", doc)
    assert _can_read(db.env("admin"), "document.document", doc)


def test_standalone_document_is_shared_with_its_group(db: SimpleNamespace) -> None:
    doc = _doc(db, "alice", group_id=db.team)
    assert _can_read(db.env("carol"), "document.document", doc)
    assert not _can_read(db.env("bob"), "document.document", doc)


def test_workspace_records_follow_the_workspace(db: SimpleNamespace) -> None:
    workspace = db.make("workspace.workspace", "alice", name="W", group_id=db.team)
    # Pages and children belong to admin: only the workspace grants access.
    page = _doc(db, "admin", workspace_id=workspace)
    other = _doc(db, "admin", "Other", workspace_id=workspace)
    definition = db.make(
        "workspace.property.definition",
        "admin",
        workspace_id=workspace,
        name="P",
        property_type="text",
    )
    source = _doc(db, "admin", "Tpl", workspace_id=workspace, is_template=True)
    records = {
        "workspace.workspace": workspace,
        "document.document": page,
        "workspace.property.definition": definition,
        "workspace.property.value": db.make(
            "workspace.property.value",
            "admin",
            document_id=page,
            property_id=definition,
            value_text="x",
        ),
        "workspace.embedded.database": db.make(
            "workspace.embedded.database",
            "admin",
            document_id=page,
            model_name="document.document",
            view_type="table",
        ),
        "workspace.link": db.make(
            "workspace.link", "admin", source_id=page, target_id=other
        ),
        "workspace.template": db.make(
            "workspace.template",
            "admin",
            workspace_id=workspace,
            name="T",
            source_document_id=source,
        ),
    }
    for model, record_id in records.items():
        assert _can_read(db.env("alice"), model, record_id), model
        assert _can_read(db.env("carol"), model, record_id), model
        assert not _can_read(db.env("bob"), model, record_id), model


def test_unowned_workspace_is_not_public(db: SimpleNamespace) -> None:
    workspace = db.make("workspace.workspace", None, name="Orphan")
    page = _doc(db, None, workspace_id=workspace)
    assert not _can_read(db.env("bob"), "workspace.workspace", workspace)
    assert not _can_read(db.env("bob"), "document.document", page)


def test_global_template_and_its_source_stay_readable(db: SimpleNamespace) -> None:
    source = _doc(db, "admin", "Blank", is_template=True)
    template = db.make(
        "workspace.template",
        "admin",
        name="Blank",
        is_global=True,
        source_document_id=source,
    )
    assert _can_read(db.env("bob"), "workspace.template", template)
    assert _can_read(db.env("bob"), "document.document", source)


def test_reading_a_deleted_document_returns_no_row(db: SimpleNamespace) -> None:
    assert db.env("bob")["document.document"].browse(999).read(["name"]) == []


def test_user_cannot_link_foreign_documents_into_own_workspace(
    db: SimpleNamespace,
) -> None:
    mine = db.make("workspace.workspace", "bob", name="Bob")
    theirs = db.make("workspace.workspace", "alice", name="Alice")
    for doc in (_doc(db, "alice"), _doc(db, "alice", workspace_id=theirs)):
        for command in ([doc], Command.link([doc])):
            with pytest.raises(AccessError):
                db.env("bob")["workspace.workspace"].browse(mine).write(
                    {"page_ids": command}
                )
        assert not _can_read(db.env("bob"), "document.document", doc)


def test_owner_can_link_own_document_into_own_workspace(db: SimpleNamespace) -> None:
    workspace = db.make("workspace.workspace", "bob", name="Bob")
    doc = _doc(db, "bob")
    db.env("bob")["workspace.workspace"].browse(workspace).write({"page_ids": [doc]})
    row = db.root["document.document"].browse(doc).read(["workspace_id"])[0]
    assert row["workspace_id"] == workspace


def test_many2one_label_does_not_reveal_a_hidden_title(db: SimpleNamespace) -> None:
    secret = _doc(db, "alice", "Merger plan")
    favorite = db.make("workspace.favorite", "bob", document_id=secret)
    row = (
        db.env("bob")["workspace.favorite"]
        .browse(favorite)
        .read(["document_id"], expand_relational=True)[0]
    )
    assert row["document_id"] == {"id": secret, "display_name": f"#{secret}"}


def test_project_hides_foreign_workspaces_without_detaching_them(
    db: SimpleNamespace,
) -> None:
    project = db.make("project.project", "bob", name="Shared")
    mine = db.make("workspace.workspace", "bob", name="Bob", project_id=project)
    theirs = db.make("workspace.workspace", "alice", name="Alice", project_id=project)

    record = db.env("bob")["project.project"].browse(project)
    row = record.read(["workspace_ids"], expand_relational=True)[0]
    assert row["workspace_ids"]["ids"] == [mine]

    db.env("bob")["project.project"].browse(project).write({"workspace_ids": [mine]})
    kept = db.root["workspace.workspace"].browse(theirs).read(["project_id"])[0]
    assert kept["project_id"] == project


def test_registration_parameter_defaults_to_disabled(db: SimpleNamespace) -> None:
    Parameters = db.root["core.parameters"]
    allowed = Parameters._model._registration_allowed
    assert allowed(db.root) is False
    record = Parameters.create({"application_name": "A", "default_language": "en"})
    assert allowed(db.root) is False
    record.write({"allow_registration": True})
    assert allowed(db.root) is True
