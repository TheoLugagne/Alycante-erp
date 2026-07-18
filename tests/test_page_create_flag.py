"""Tests for optional list-page 'create' flag in page definitions."""

from __future__ import annotations

import pytest

from alycante.exceptions import AlycanteError
from alycante.http.pages import PageDefinition, _build_page_definition


def _list_page_raw(**overrides: object) -> dict[str, object]:
    raw: dict[str, object] = {
        "id": "demo.contact.list",
        "type": "list",
        "path": "/demo/contacts",
        "model": "demo.contact",
    }
    raw.update(overrides)
    return raw


def test_build_page_definition_parses_create_false() -> None:
    page = _build_page_definition(
        "demo",
        _list_page_raw(create=False),
        context="Addon demo",
    )

    assert page.create is False


def test_build_page_definition_omits_create_when_unset() -> None:
    page = _build_page_definition(
        "demo",
        _list_page_raw(),
        context="Addon demo",
    )

    assert page.create is None


def test_page_definition_as_dict_includes_create_false() -> None:
    page = PageDefinition(
        page_id="demo.contact.list",
        addon="demo",
        type="list",
        path="/demo/contacts",
        model="demo.contact",
        create=False,
    )

    assert page.as_dict()["create"] is False


def test_page_definition_as_dict_omits_create_when_unset() -> None:
    page = PageDefinition(
        page_id="demo.contact.list",
        addon="demo",
        type="list",
        path="/demo/contacts",
        model="demo.contact",
    )

    assert "create" not in page.as_dict()


def test_build_page_definition_rejects_non_boolean_create() -> None:
    with pytest.raises(AlycanteError, match="must define boolean 'create' when set"):
        _build_page_definition(
            "demo",
            _list_page_raw(create="no"),
            context="Addon demo",
        )
