"""Domain and order parsing for ORM search queries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, Sequence

from alycante.exceptions import ValidationError
from alycante.orm.fields import Field

DOMAIN_OPERATORS = {
    "=": "=",
    "!=": "!=",
    ">": ">",
    "<": "<",
    ">=": ">=",
    "<=": "<=",
    "in": "IN",
    "like": "LIKE",
    "ilike": "ILIKE",
}

ORDER_DIRECTIONS = frozenset({"ASC", "DESC"})

_CHILD_ALIAS = "__main"


class DomainModel(Protocol):
    """Minimal model interface required by the domain parser."""

    _name: str | None
    _table: str | None
    _fields: dict[str, Field]


@dataclass(slots=True)
class DomainQuery:
    """Parsed domain with SQL fragments for search queries."""

    where_sql: str
    params: list[Any]
    from_sql: str
    id_column: str

    def add_joins(self, joins: list[str]) -> None:
        """Append delegation JOIN clauses when ordering on delegated fields."""
        for join in joins:
            if join in self.from_sql:
                continue
            self.from_sql = f"{self.from_sql} {join}"
        if self.id_column == "id" and _CHILD_ALIAS in self.from_sql:
            self.id_column = f"{_CHILD_ALIAS}.id"


def _parent_alias(parent_name: str) -> str:
    return f'__del_{parent_name.replace(".", "_")}'


def _ensure_parent_join(
    model: DomainModel,
    parent_name: str,
    fk_field: str,
    joins: list[str],
    join_aliases: dict[str, str],
) -> str:
    if parent_name in join_aliases:
        return join_aliases[parent_name]

    from alycante.orm.models import resolve_model

    model_registry = getattr(model, "_registry", None)
    if model_registry is not None and parent_name in model_registry:
        parent_cls = model_registry[parent_name]
    else:
        parent_cls = resolve_model(parent_name)
    if parent_cls is None:
        raise ValidationError(
            f"Unknown delegated parent model {parent_name!r} on {model._name!r}."
        )
    parent_table = parent_cls._table
    if not parent_table:
        raise ValidationError(
            f"Delegated parent model {parent_name!r} has no SQL table."
        )

    parent_alias = _parent_alias(parent_name)
    child_table = model._table
    assert child_table is not None
    joins.append(
        f'JOIN "{parent_table}" AS {parent_alias} '
        f'ON {_CHILD_ALIAS}."{fk_field}" = {parent_alias}.id'
    )
    join_aliases[parent_name] = parent_alias
    return parent_alias


def _field_sql_column(
    model: DomainModel,
    field_name: str,
    field: Field,
    joins: list[str],
    join_aliases: dict[str, str],
) -> str:
    if getattr(field, "inherited", False):
        parent_name = field.inherited_from
        fk_field = field.delegate_via
        if not parent_name or not fk_field:
            raise ValidationError(
                f"Delegated field {field_name!r} on {model._name!r} is incomplete."
            )
        parent_alias = _ensure_parent_join(
            model,
            parent_name,
            fk_field,
            joins,
            join_aliases,
        )
        return f'{parent_alias}."{field_name}"'

    return f'{_CHILD_ALIAS}."{field_name}"'


def _compile_domain_leaf(
    term: Any,
    model: DomainModel,
    joins: list[str],
    join_aliases: dict[str, str],
) -> tuple[str, list[Any]]:
    if not isinstance(term, (list, tuple)) or len(term) != 3:
        raise ValidationError(f"Invalid domain term: {term!r}.")

    field_name, operator, value = term
    if not isinstance(field_name, str):
        raise ValidationError(f"Invalid domain field name: {field_name!r}.")
    if operator not in DOMAIN_OPERATORS:
        raise ValidationError(f"Unsupported domain operator: {operator!r}.")

    field = model._fields.get(field_name)
    if field is None:
        raise ValidationError(
            f"Unknown field {field_name!r} on model {model._name!r}."
        )

    from alycante.orm.filestore import compile_filestore_domain_leaf, is_filestore_field

    if is_filestore_field(field):
        loc_name = field.filestore
        loc_field = model._fields.get(loc_name) if loc_name else None
        if loc_field is None:
            raise ValidationError(
                f"Filestore field {field_name!r} on {model._name!r} has no "
                f"location column {loc_name!r}."
            )
        column = _field_sql_column(
            model,
            loc_name,
            loc_field,
            joins,
            join_aliases,
        )
        return compile_filestore_domain_leaf(
            field,
            field_name,
            operator,
            value,
            column,
        )

    column = _field_sql_column(
        model,
        field_name,
        field,
        joins,
        join_aliases,
    )
    sql_operator = DOMAIN_OPERATORS[operator]
    params: list[Any] = []

    if operator == "in":
        if not isinstance(value, (list, tuple, set)):
            raise ValidationError(
                f"Operator 'in' requires a sequence, got {type(value).__name__}."
            )
        values = list(value)
        if not values:
            return "FALSE", []
        placeholders = ", ".join("%s" for _ in values)
        clause = f"{column} IN ({placeholders})"
        params.extend(field.convert_to_column(item) for item in values)
        return clause, params

    if operator == "=" and value is None:
        return f"{column} IS NULL", []
    if operator == "!=" and value is None:
        return f"{column} IS NOT NULL", []

    return f"{column} {sql_operator} %s", [field.convert_to_column(value)]


def _domain_has_combinators(domain: Sequence[Any]) -> bool:
    return any(
        isinstance(term, str) and term in ("&", "|", "!")
        for term in domain
    )


def _parse_domain_expression(
    domain: Sequence[Any],
    model: DomainModel,
    joins: list[str],
    join_aliases: dict[str, str],
) -> tuple[str, list[Any]]:
    if not domain:
        return "TRUE", []

    if not _domain_has_combinators(domain):
        clauses: list[str] = []
        params: list[Any] = []
        for term in domain:
            clause, term_params = _compile_domain_leaf(
                term,
                model,
                joins,
                join_aliases,
            )
            clauses.append(clause)
            params.extend(term_params)
        if not clauses:
            return "TRUE", []
        return " AND ".join(clauses), params

    stack: list[tuple[str, list[Any]]] = []
    for token in reversed(domain):
        if token == "!":
            if not stack:
                raise ValidationError("Invalid domain expression: missing operand for '!'")
            clause, params = stack.pop()
            stack.append((f"NOT ({clause})", params))
            continue
        if token == "&":
            if len(stack) < 2:
                raise ValidationError("Invalid domain expression: missing operand for '&'")
            right_clause, right_params = stack.pop()
            left_clause, left_params = stack.pop()
            stack.append(
                (
                    f"({left_clause}) AND ({right_clause})",
                    left_params + right_params,
                )
            )
            continue
        if token == "|":
            if len(stack) < 2:
                raise ValidationError("Invalid domain expression: missing operand for '|'")
            right_clause, right_params = stack.pop()
            left_clause, left_params = stack.pop()
            stack.append(
                (
                    f"({left_clause}) OR ({right_clause})",
                    left_params + right_params,
                )
            )
            continue
        if isinstance(token, str):
            raise ValidationError(f"Unsupported domain combinator: {token!r}.")

        stack.append(
            _compile_domain_leaf(token, model, joins, join_aliases)
        )

    if len(stack) != 1:
        raise ValidationError("Invalid domain expression.")
    return stack[0]


def build_domain_query(
    domain: Sequence[Any],
    model: DomainModel,
) -> DomainQuery:
    """Convert a domain list into SQL fragments for ``SELECT id ...`` queries."""
    child_table = model._table
    if not child_table:
        raise ValidationError(f"Model {model._name!r} has no SQL table.")

    joins: list[str] = []
    join_aliases: dict[str, str] = {}
    where_sql, params = _parse_domain_expression(domain, model, joins, join_aliases)

    from_sql = f'"{child_table}" AS {_CHILD_ALIAS}'
    if joins:
        from_sql = f"{from_sql} {' '.join(joins)}"

    return DomainQuery(
        where_sql=where_sql,
        params=params,
        from_sql=from_sql,
        id_column=f"{_CHILD_ALIAS}.id",
    )


def parse_domain(
    domain: Sequence[Any],
    model: DomainModel,
) -> tuple[str, list[Any]]:
    """Convert a domain list into a SQL ``WHERE`` clause and parameters."""
    query = build_domain_query(domain, model)
    return query.where_sql, query.params


def parse_order(
    order: str,
    model: DomainModel,
    *,
    domain_query: DomainQuery | None = None,
) -> str:
    """Convert an order string (``name desc, id``) into SQL ``ORDER BY`` clauses."""
    joins: list[str] = []
    join_aliases: dict[str, str] = {}
    parts: list[str] = []

    for chunk in order.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        tokens = chunk.split()
        field_name = tokens[0]
        direction = tokens[1].upper() if len(tokens) > 1 else "ASC"
        field = model._fields.get(field_name)
        if field is None:
            raise ValidationError(
                f"Unknown order field {field_name!r} on model {model._name!r}."
            )
        if direction not in ORDER_DIRECTIONS:
            raise ValidationError(f"Invalid order direction: {direction!r}.")
        from alycante.orm.filestore import is_filestore_field

        if is_filestore_field(field):
            loc_name = field.filestore
            loc_field = model._fields.get(loc_name) if loc_name else None
            if loc_field is None:
                raise ValidationError(
                    f"Filestore field {field_name!r} on {model._name!r} has no "
                    f"location column {loc_name!r}."
                )
            column = _field_sql_column(
                model,
                loc_name,
                loc_field,
                joins,
                join_aliases,
            )
        else:
            column = _field_sql_column(
                model,
                field_name,
                field,
                joins,
                join_aliases,
            )
        parts.append(f"{column} {direction}")

    if not parts:
        raise ValidationError("Order clause is empty.")

    if domain_query is not None and joins:
        existing_from = domain_query.from_sql
        extra_joins = [join for join in joins if join not in existing_from]
        if extra_joins and _CHILD_ALIAS not in existing_from:
            raise ValidationError(
                "Delegated order fields require delegated domain terms in the same query."
            )
        if extra_joins:
            domain_query.add_joins(extra_joins)

    return ", ".join(parts)


__all__ = [
    "DOMAIN_OPERATORS",
    "ORDER_DIRECTIONS",
    "DomainModel",
    "DomainQuery",
    "build_domain_query",
    "parse_domain",
    "parse_order",
]
