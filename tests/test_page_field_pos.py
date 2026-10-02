"""Tests for optional field-spec 'pos' in page definitions."""

from __future__ import annotations

import pytest

from alycante.exceptions import AlycanteError
from alycante.http.pages import _build_page_definition


def _form_page_raw(**overrides: object) -> dict[str, object]:
    raw: dict[str, object] = {
        "id": "demo.contact.form",
        "type": "form",
        "path": "/demo/contacts/:id",
        "model": "demo.contact",
    }
    raw.update(overrides)
    return raw


@pytest.mark.parametrize("pos", ["left", "right", "full"])
def test_build_page_definition_accepts_field_pos(pos: str) -> None:
    page = _build_page_definition(
        "demo",
        _form_page_raw(fields=[{"name": "name", "pos": pos}]),
        context="Addon demo",
    )

    assert page.fields == ["name"]
    assert page.field_specs == [{"name": "name", "pos": pos}]


def test_build_page_definition_omits_field_pos_when_unset() -> None:
    page = _build_page_definition(
        "demo",
        _form_page_raw(fields=["name", {"name": "priority"}]),
        context="Addon demo",
    )

    assert page.field_specs == [{"name": "name"}, {"name": "priority"}]


def test_build_page_definition_rejects_invalid_field_pos() -> None:
    with pytest.raises(AlycanteError, match="has invalid pos 'center'"):
        _build_page_definition(
            "demo",
            _form_page_raw(fields=[{"name": "name", "pos": "center"}]),
            context="Addon demo",
        )


def test_build_page_definition_rejects_non_string_field_pos() -> None:
    with pytest.raises(AlycanteError, match="has invalid pos None"):
        _build_page_definition(
            "demo",
            _form_page_raw(fields=[{"name": "name", "pos": None}]),
            context="Addon demo",
        )
