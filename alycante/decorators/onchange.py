"""``@onchange`` decorator for form onchange handler metadata."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from alycante.decorators._markers import ONCHANGE_FIELDS
from alycante.decorators.depends import _validate_field_names

F = TypeVar("F", bound=Callable[..., object])


def onchange(*field_names: str) -> Callable[[F], F]:
    """Declare form fields that trigger an onchange handler.

    The handler is an instance method taking only ``self`` (a draft recordset).
    This decorator only stores trigger field names; the ORM builds the
    registry and runs handlers.
    """

    fields = _validate_field_names(*field_names, decorator="@onchange")

    def decorator(func: F) -> F:
        existing = getattr(func, ONCHANGE_FIELDS, ())
        merged = tuple(dict.fromkeys((*existing, *fields)))
        setattr(func, ONCHANGE_FIELDS, merged)
        return func

    return decorator


def get_onchange_fields(func: Callable[..., object]) -> tuple[str, ...]:
    """Return onchange trigger fields declared on *func*, if any."""
    value = getattr(func, ONCHANGE_FIELDS, ())
    if not value:
        return ()
    return tuple(value)


__all__ = ["onchange", "get_onchange_fields"]
