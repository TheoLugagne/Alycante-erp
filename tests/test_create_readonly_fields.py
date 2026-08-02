"""Tests for create-time handling of readonly stored fields."""

from __future__ import annotations

from alycante.orm import Model, fields
from alycante.orm.commands import _prepare_values, _split_values
from alycante.orm.models import ModelRegistry, Recordset


def _make_access_model(reg: ModelRegistry) -> type[Model]:
    class Access(Model):
        _name = "test.access"
        _registry = reg
        _table = "test_access"

        name = fields.Char(required=True, readonly=True)
        code = fields.Char()

    reg.resolve_inheritance()
    return Access


def test_split_values_allows_readonly_fields_on_create() -> None:
    reg = ModelRegistry()
    Access = _make_access_model(reg)

    local, _, _ = _split_values(
        Access,
        {"name": "access.admin", "code": "ADM"},
        create=True,
    )

    assert local == {"name": "access.admin", "code": "ADM"}


def test_split_values_skips_readonly_fields_on_write() -> None:
    reg = ModelRegistry()
    Access = _make_access_model(reg)

    local, _, _ = _split_values(
        Access,
        {"name": "access.admin", "code": "ADM"},
    )

    assert local == {"code": "ADM"}


def test_prepare_values_allows_readonly_fields_on_create() -> None:
    reg = ModelRegistry()
    Access = _make_access_model(reg)
    recordset = Recordset(None, Access)  # type: ignore[arg-type]

    prepared = _prepare_values(
        recordset,
        {"name": "access.admin", "code": "ADM"},
        create=True,
    )

    assert prepared == {"name": "access.admin", "code": "ADM"}


def test_prepare_values_skips_readonly_fields_on_write() -> None:
    reg = ModelRegistry()
    Access = _make_access_model(reg)
    recordset = Recordset(None, Access)  # type: ignore[arg-type]

    prepared = _prepare_values(recordset, {"name": "access.admin", "code": "ADM"})

    assert prepared == {"code": "ADM"}
