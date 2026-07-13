"""Tests for @depends and @onchange decorator metadata."""

from __future__ import annotations

import pytest

from alycante.decorators import depends, get_depends_fields, get_onchange_fields, onchange
from alycante.decorators._markers import DEPENDS_FIELDS, ONCHANGE_FIELDS


def test_depends_stores_flat_field_names() -> None:
    @depends("quantity", "unit_price")
    def _compute_amount(self) -> None:
        pass

    assert get_depends_fields(_compute_amount) == ("quantity", "unit_price")
    assert getattr(_compute_amount, DEPENDS_FIELDS) == ("quantity", "unit_price")


def test_depends_stores_dotted_paths() -> None:
    @depends("partner_id", "partner_id.name")
    def _compute_partner_label(self) -> None:
        pass

    assert get_depends_fields(_compute_partner_label) == ("partner_id", "partner_id.name")


def test_depends_merges_without_duplicates() -> None:
    @depends("quantity")
    @depends("unit_price", "quantity")
    def _compute_amount(self) -> None:
        pass

    assert set(get_depends_fields(_compute_amount)) == {"quantity", "unit_price"}


def test_depends_requires_at_least_one_field() -> None:
    with pytest.raises(TypeError, match="requires at least one field name"):
        depends()


def test_depends_rejects_empty_field_name() -> None:
    with pytest.raises(TypeError, match="non-empty strings"):
        depends("quantity", "")


def test_onchange_stores_trigger_fields() -> None:
    @onchange("quantity", "unit_price")
    def _onchange_amount(self) -> None:
        pass

    assert get_onchange_fields(_onchange_amount) == ("quantity", "unit_price")
    assert getattr(_onchange_amount, ONCHANGE_FIELDS) == ("quantity", "unit_price")


def test_onchange_merges_without_duplicates() -> None:
    @onchange("name")
    @onchange("quantity", "name")
    def _onchange_amount(self) -> None:
        pass

    assert set(get_onchange_fields(_onchange_amount)) == {"name", "quantity"}


def test_onchange_requires_at_least_one_field() -> None:
    with pytest.raises(TypeError, match="requires at least one field name"):
        onchange()


def test_onchange_rejects_empty_field_name() -> None:
    with pytest.raises(TypeError, match="non-empty strings"):
        onchange("name", "")


def test_get_depends_fields_returns_empty_for_undecorated_method() -> None:
    def plain(self) -> None:
        pass

    assert get_depends_fields(plain) == ()


def test_get_onchange_fields_returns_empty_for_undecorated_method() -> None:
    def plain(self) -> None:
        pass

    assert get_onchange_fields(plain) == ()
