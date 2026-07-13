"""Model method decorators (metadata only; execution lives in the ORM)."""

from alycante.decorators._markers import DEPENDS_FIELDS, ONCHANGE_FIELDS
from alycante.decorators.depends import depends, get_depends_fields
from alycante.decorators.onchange import get_onchange_fields, onchange

__all__ = [
    "DEPENDS_FIELDS",
    "ONCHANGE_FIELDS",
    "depends",
    "get_depends_fields",
    "get_onchange_fields",
    "onchange",
]
