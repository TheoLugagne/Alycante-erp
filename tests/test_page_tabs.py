"""Tests for form tabs, field tab, and field sequence in page definitions."""

from __future__ import annotations

import pytest

from alycante.exceptions import AlycanteError
from alycante.http.pages import PageDefinition, _build_page_definition, _merge_extension_metadata


def _form_page_raw(**overrides: object) -> dict[str, object]:
    raw: dict[str, object] = {
        "id": "demo.contact.form",
        "type": "form",
        "path": "/demo/contacts/:id",
        "model": "demo.contact",
    }
    raw.update(overrides)
    return raw


def _form_page(
    page_id: str,
    *,
    inherit: str | None = None,
    fields: list[str] | None = None,
    field_specs: list[dict[str, object]] | None = None,
    tabs: list[dict[str, object]] | None = None,
    sequence: int = 10,
) -> PageDefinition:
    names = fields if fields is not None else ["name"]
    specs = field_specs if field_specs is not None else [{"name": name} for name in names]
    return PageDefinition(
        page_id=page_id,
        addon="demo",
        type="form",
        path="/demo/contacts/:id",
        model="demo.contact",
        inherit=inherit,
        sequence=sequence,
        fields=list(names),
        field_specs=list(specs),
        tabs=list(tabs or []),
    )


def test_build_page_definition_accepts_tabs_field_tab_and_sequence() -> None:
    page = _build_page_definition(
        "demo",
        _form_page_raw(
            fields=[
                "name",
                {"name": "priority", "pos": "right", "sequence": 20},
                {
                    "name": "task_ids",
                    "widget": "one2many_list",
                    "tab": "tasks",
                    "sequence": 0,
                },
            ],
            tabs=[
                {"id": "tasks", "label": "Tasks"},
                {"id": "milestones", "label": "Milestones"},
            ],
        ),
        context="Addon demo",
    )

    assert page.fields == ["name", "priority", "task_ids"]
    assert page.field_specs == [
        {"name": "name"},
        {"name": "priority", "pos": "right", "sequence": 20},
        {"name": "task_ids", "widget": "one2many_list", "tab": "tasks", "sequence": 0},
    ]
    assert page.tabs == [
        {"id": "tasks", "label": "Tasks"},
        {"id": "milestones", "label": "Milestones"},
    ]


def test_build_page_definition_orders_tabs_by_sequence() -> None:
    page = _build_page_definition(
        "demo",
        _form_page_raw(
            tabs=[
                {"id": "milestones", "label": "Milestones", "sequence": 20},
                {"id": "notes", "label": "Notes"},
                {"id": "tasks", "label": "Tasks", "sequence": 5},
            ],
        ),
        context="Addon demo",
    )

    assert page.tabs == [
        {"id": "tasks", "label": "Tasks", "sequence": 5},
        {"id": "notes", "label": "Notes"},
        {"id": "milestones", "label": "Milestones", "sequence": 20},
    ]


def test_build_page_definition_keeps_tab_declaration_order_on_equal_sequence() -> None:
    page = _build_page_definition(
        "demo",
        _form_page_raw(
            tabs=[
                {"id": "tasks", "label": "Tasks", "sequence": 10},
                {"id": "milestones", "label": "Milestones", "sequence": 10},
            ],
        ),
        context="Addon demo",
    )

    assert [tab["id"] for tab in page.tabs] == ["tasks", "milestones"]


@pytest.mark.parametrize("sequence", ["10", 1.5, True, None])
def test_build_page_definition_rejects_non_integer_tab_sequence(sequence: object) -> None:
    with pytest.raises(AlycanteError, match="tab 'tasks' has invalid sequence"):
        _build_page_definition(
            "demo",
            _form_page_raw(
                tabs=[{"id": "tasks", "label": "Tasks", "sequence": sequence}],
            ),
            context="Addon demo",
        )


def test_build_page_definition_omits_tab_and_sequence_when_unset() -> None:
    page = _build_page_definition(
        "demo",
        _form_page_raw(fields=["name", {"name": "priority"}]),
        context="Addon demo",
    )

    assert page.tabs == []
    assert page.field_specs == [{"name": "name"}, {"name": "priority"}]
    assert "tabs" not in page.as_dict()


def test_page_definition_as_dict_translates_tab_labels(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("alycante.http.pages._", lambda value: f"[{value}]")
    page = _form_page(
        "demo.contact.form",
        tabs=[{"id": "tasks", "label": "Tasks"}],
    )

    assert page.as_dict()["tabs"] == [{"id": "tasks", "label": "[Tasks]"}]


def test_build_page_definition_rejects_unknown_tab_id() -> None:
    with pytest.raises(AlycanteError, match="references unknown tab 'missing'"):
        _build_page_definition(
            "demo",
            _form_page_raw(
                fields=[{"name": "task_ids", "tab": "missing"}],
                tabs=[{"id": "tasks", "label": "Tasks"}],
            ),
            context="Addon demo",
        )


def test_build_page_definition_rejects_duplicate_tab_id() -> None:
    with pytest.raises(AlycanteError, match="tab id 'tasks' is duplicated"):
        _build_page_definition(
            "demo",
            _form_page_raw(
                tabs=[
                    {"id": "tasks", "label": "Tasks"},
                    {"id": " tasks ", "label": "Other"},
                ],
            ),
            context="Addon demo",
        )


@pytest.mark.parametrize("sequence", ["10", 1.5, True, None])
def test_build_page_definition_rejects_non_integer_field_sequence(sequence: object) -> None:
    with pytest.raises(AlycanteError, match="has invalid sequence"):
        _build_page_definition(
            "demo",
            _form_page_raw(fields=[{"name": "priority", "sequence": sequence}]),
            context="Addon demo",
        )


def test_build_page_definition_rejects_empty_field_tab() -> None:
    with pytest.raises(AlycanteError, match="non-empty string 'tab'"):
        _build_page_definition(
            "demo",
            _form_page_raw(fields=[{"name": "task_ids", "tab": "  "}]),
            context="Addon demo",
        )


def test_extension_can_reference_parent_tab_before_merge() -> None:
    page = _build_page_definition(
        "demo",
        _form_page_raw(
            id="demo.contact.form.extra",
            inherit="demo.contact.form",
            fields=[{"name": "tag_ids", "tab": "tasks", "sequence": 1}],
        ),
        context="Addon demo",
    )

    assert page.field_specs == [{"name": "tag_ids", "tab": "tasks", "sequence": 1}]
    assert page.tabs == []


def test_merge_appends_extension_tab_and_keeps_parent_label() -> None:
    parent = _form_page(
        "demo.contact.form",
        fields=["name"],
        tabs=[{"id": "tasks", "label": "Tasks"}],
    )
    extension = _form_page(
        "demo.contact.form.extra",
        inherit="demo.contact.form",
        fields=["milestone_ids", "tag_ids"],
        field_specs=[
            {"name": "milestone_ids", "tab": "milestones", "sequence": 1},
            {"name": "tag_ids", "tab": "tasks"},
        ],
        tabs=[
            {"id": "tasks", "label": "Replaced"},
            {"id": "milestones", "label": "Milestones"},
        ],
    )
    pages_by_id = {
        parent.page_id: parent,
        extension.page_id: extension,
    }

    _merge_extension_metadata(parent, [extension], pages_by_id=pages_by_id)

    assert parent.tabs == [
        {"id": "tasks", "label": "Tasks"},
        {"id": "milestones", "label": "Milestones"},
    ]
    assert parent.fields == ["name", "milestone_ids", "tag_ids"]
    assert parent.field_specs[-2:] == [
        {"name": "milestone_ids", "tab": "milestones", "sequence": 1},
        {"name": "tag_ids", "tab": "tasks"},
    ]


def test_merge_rejects_extension_field_on_unknown_tab() -> None:
    parent = _form_page(
        "demo.contact.form",
        fields=["name"],
        tabs=[{"id": "tasks", "label": "Tasks"}],
    )
    extension = _form_page(
        "demo.contact.form.extra",
        inherit="demo.contact.form",
        fields=["tag_ids"],
        field_specs=[{"name": "tag_ids", "tab": "missing"}],
    )
    pages_by_id = {
        parent.page_id: parent,
        extension.page_id: extension,
    }

    with pytest.raises(AlycanteError, match="references unknown tab 'missing'"):
        _merge_extension_metadata(parent, [extension], pages_by_id=pages_by_id)

    assert parent.fields == ["name"]
    assert parent.tabs == [{"id": "tasks", "label": "Tasks"}]


def test_merge_orders_extension_tab_by_sequence() -> None:
    parent = _form_page(
        "demo.contact.form",
        fields=["name"],
        tabs=[
            {"id": "tasks", "label": "Tasks", "sequence": 10},
            {"id": "milestones", "label": "Milestones", "sequence": 20},
        ],
    )
    extension = _form_page(
        "demo.contact.form.extra",
        inherit="demo.contact.form",
        fields=["workspace_ids"],
        field_specs=[{"name": "workspace_ids", "tab": "workspaces"}],
        tabs=[{"id": "workspaces", "label": "Workspaces", "sequence": 15}],
    )
    pages_by_id = {
        parent.page_id: parent,
        extension.page_id: extension,
    }

    _merge_extension_metadata(parent, [extension], pages_by_id=pages_by_id)

    assert parent.tabs == [
        {"id": "tasks", "label": "Tasks", "sequence": 10},
        {"id": "workspaces", "label": "Workspaces", "sequence": 15},
        {"id": "milestones", "label": "Milestones", "sequence": 20},
    ]


def test_merge_keeps_parent_tab_sequence() -> None:
    parent = _form_page(
        "demo.contact.form",
        tabs=[{"id": "tasks", "label": "Tasks", "sequence": 30}],
    )
    extension = _form_page(
        "demo.contact.form.extra",
        inherit="demo.contact.form",
        tabs=[{"id": "tasks", "label": "Replaced", "sequence": 1}],
    )
    pages_by_id = {
        parent.page_id: parent,
        extension.page_id: extension,
    }

    _merge_extension_metadata(parent, [extension], pages_by_id=pages_by_id)

    assert parent.tabs == [{"id": "tasks", "label": "Tasks", "sequence": 30}]
