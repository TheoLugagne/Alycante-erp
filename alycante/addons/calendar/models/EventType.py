from __future__ import annotations

import re
from typing import Any

from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields

_COLOR_RE = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$")


class EventType(Model):
    _name = "calendar.event.type"
    _description = "Calendar Event Type"
    _order = "sequence, id"

    name = fields.Char(required=True, string="Name")
    color = fields.Char(string="Color")
    sequence = fields.Integer(default=10, string="Sequence")
    event_ids = fields.One2Many(
        "calendar.event",
        inverse="event_type_id",
        string="Events",
    )

    def create(self, vals: dict[str, Any]) -> Any:
        vals = dict(vals)
        _validate_color(vals.get("color"))
        return super().create(vals)

    @classmethod
    def _check_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if "color" in vals:
            _validate_color(vals.get("color"))


def _validate_color(value: Any) -> None:
    if value is None or value == "":
        return
    if not _COLOR_RE.fullmatch(str(value)):
        raise ValidationError(_("Color must be a hex code such as #3b82f6."))
