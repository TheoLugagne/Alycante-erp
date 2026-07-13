"""``@depends`` decorator for computed field dependency metadata."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from alycante.decorators._markers import DEPENDS_FIELDS

F = TypeVar("F", bound=Callable[..., object])


def _validate_field_names(*field_names: str, decorator: str) -> tuple[str, ...]:
    if not field_names:
        raise TypeError(f"{decorator}() requires at least one field name.")
    for name in field_names:
        if not isinstance(name, str) or not name:
            raise TypeError(
                f"{decorator}() field names must be non-empty strings, got {name!r}."
            )
    return field_names


def depends(*field_names: str) -> Callable[[F], F]:
    """Declare compute dependencies on a model method.

    Accepts flat field names and dotted paths (for example ``"quantity"`` or
    ``"partner_id.name"``). Only stores the raw strings; the ORM validates and
    resolves them when building the compute graph.
    """

    deps = _validate_field_names(*field_names, decorator="@depends")

    def decorator(func: F) -> F:
        existing = getattr(func, DEPENDS_FIELDS, ())
        merged = tuple(dict.fromkeys((*existing, *deps)))
        setattr(func, DEPENDS_FIELDS, merged)
        return func

    return decorator


def get_depends_fields(func: Callable[..., object]) -> tuple[str, ...]:
    """Return dependency paths declared on *func*, if any."""
    value = getattr(func, DEPENDS_FIELDS, ())
    if not value:
        return ()
    return tuple(value)


__all__ = ["depends", "get_depends_fields"]
