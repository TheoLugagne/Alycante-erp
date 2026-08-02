"""Tests for ORM domain parsing."""

from __future__ import annotations

import pytest

from alycante.exceptions import ValidationError
from alycante.orm import Model, fields
from alycante.orm.domains import build_domain_query
from alycante.orm.models import ModelRegistry


def _template_model() -> type[Model]:
    reg = ModelRegistry()

    class Template(Model):
        _name = "workspace.template"
        _registry = reg
        _table = "workspace_template"

        workspace_id = fields.Many2One("workspace.workspace", index=True)
        name = fields.Char(required=True)
        is_global = fields.Boolean(default=False)
        is_default = fields.Boolean(default=False)

    reg.resolve_inheritance()
    return Template


def test_build_domain_query_implicit_and() -> None:
    Template = _template_model()

    query = build_domain_query(
        [("workspace_id", "=", 1), ("is_default", "=", True)],
        Template,
    )

    assert query.where_sql == (
        '__main."workspace_id" = %s AND __main."is_default" = %s'
    )
    assert query.params == [1, True]


def test_build_domain_query_or_combinator() -> None:
    Template = _template_model()

    query = build_domain_query(
        [
            "|",
            ("workspace_id", "=", 1),
            ("is_global", "=", True),
        ],
        Template,
    )

    assert query.where_sql == (
        '(__main."is_global" = %s) OR (__main."workspace_id" = %s)'
    )
    assert query.params == [True, 1]


def test_build_domain_query_explicit_and_combinator() -> None:
    Template = _template_model()

    query = build_domain_query(
        [
            "&",
            ("workspace_id", "=", 1),
            ("is_global", "=", False),
        ],
        Template,
    )

    assert query.where_sql == (
        '(__main."is_global" = %s) AND (__main."workspace_id" = %s)'
    )
    assert query.params == [False, 1]


def test_build_domain_query_nested_or() -> None:
    Template = _template_model()

    query = build_domain_query(
        [
            "|",
            "|",
            ("workspace_id", "=", 1),
            ("workspace_id", "=", 2),
            ("is_global", "=", True),
        ],
        Template,
    )

    assert query.where_sql == (
        '(__main."is_global" = %s) OR '
        '((__main."workspace_id" = %s) OR (__main."workspace_id" = %s))'
    )
    assert query.params == [True, 2, 1]


def test_build_domain_query_not_combinator() -> None:
    Template = _template_model()

    query = build_domain_query(
        ["!", ("is_global", "=", True)],
        Template,
    )

    assert query.where_sql == 'NOT (__main."is_global" = %s)'
    assert query.params == [True]


def test_build_domain_query_empty_domain() -> None:
    Template = _template_model()

    query = build_domain_query([], Template)

    assert query.where_sql == "TRUE"
    assert query.params == []


def test_build_domain_query_rejects_invalid_or_expression() -> None:
    Template = _template_model()

    with pytest.raises(ValidationError, match="missing operand for '\\|'"):
        build_domain_query(["|", ("workspace_id", "=", 1)], Template)
