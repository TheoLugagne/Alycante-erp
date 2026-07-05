"""Domain and order parsing for ORM search queries."""

from __future__ import annotations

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


class DomainModel(Protocol):
    """Minimal model interface required by the domain parser."""

    _name: str | None
    _fields: dict[str, Field]


def parse_domain(
    domain: Sequence[Any],
    model: DomainModel,
) -> tuple[str, list[Any]]:
    """Convert a Phase 1 domain list into a SQL ``WHERE`` clause and parameters."""
    if not domain:
        return "TRUE", []

    clauses: list[str] = []
    params: list[Any] = []

    for term in domain:
        if isinstance(term, str):
            if term not in ("&", "|", "!"):
                raise ValidationError(f"Unsupported domain combinator: {term!r}.")
            if term != "&":
                raise ValidationError(
                    f"Domain combinator {term!r} is not supported in Phase 1."
                )
            continue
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

        column = f'"{field_name}"'
        sql_operator = DOMAIN_OPERATORS[operator]

        if operator == "in":
            if not isinstance(value, (list, tuple, set)):
                raise ValidationError(
                    f"Operator 'in' requires a sequence, got {type(value).__name__}."
                )
            values = list(value)
            if not values:
                clauses.append("FALSE")
                continue
            placeholders = ", ".join("%s" for _ in values)
            clauses.append(f"{column} IN ({placeholders})")
            params.extend(field.convert_to_column(item) for item in values)
            continue

        if operator == "=" and value is None:
            clauses.append(f"{column} IS NULL")
            continue
        if operator == "!=" and value is None:
            clauses.append(f"{column} IS NOT NULL")
            continue

        clauses.append(f"{column} {sql_operator} %s")
        params.append(field.convert_to_column(value))

    if not clauses:
        return "TRUE", []
    return " AND ".join(clauses), params


def parse_order(order: str, model: DomainModel) -> str:
    """Convert an order string (``name desc, id``) into SQL ``ORDER BY`` clauses."""
    parts: list[str] = []
    for chunk in order.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        tokens = chunk.split()
        field_name = tokens[0]
        direction = tokens[1].upper() if len(tokens) > 1 else "ASC"
        if field_name not in model._fields:
            raise ValidationError(
                f"Unknown order field {field_name!r} on model {model._name!r}."
            )
        if direction not in ORDER_DIRECTIONS:
            raise ValidationError(f"Invalid order direction: {direction!r}.")
        parts.append(f'"{field_name}" {direction}')
    if not parts:
        raise ValidationError("Order clause is empty.")
    return ", ".join(parts)


__all__ = [
    "DOMAIN_OPERATORS",
    "ORDER_DIRECTIONS",
    "DomainModel",
    "parse_domain",
    "parse_order",
]
