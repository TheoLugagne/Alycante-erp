"""Tests for field default metadata exposed to the frontend."""

from __future__ import annotations

from alycante.http.metadata import introspect_model_fields
from alycante.modules.registry import load_addons


def test_introspect_model_fields_includes_defaults() -> None:
    registry = load_addons(["core"])
    model_access = registry["core.model.access"]
    fields = {field["name"]: field for field in introspect_model_fields(model_access)}

    assert fields["perm_read"]["default"] is True
    assert fields["perm_write"]["default"] is False
    assert fields["perm_create"]["default"] is False
    assert fields["perm_unlink"]["default"] is False
    assert "default" not in fields["model_id"]
