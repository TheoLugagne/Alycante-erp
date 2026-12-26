from __future__ import annotations

from typing import Any

from alycante.models import Model
from alycante.fields import fields

class CoreParameters(Model):
    _name = "core.parameters"
    _description = "Parameters"

    application_name = fields.Char(required=True, default="Alycante")
    default_language = fields.Selection(required=True, selection=[('en', 'English'), ('fr', 'Français')], default='en')
    maintenance_mode = fields.Boolean(required=True, default=False)
    dark_mode = fields.Boolean(required=True, default=False, string="Dark Mode")
    allow_registration = fields.Boolean(required=True, default=False, string="Allow Registration")

    @classmethod
    def _registration_allowed(cls, env: Any) -> bool:
        """Return whether visitors may create their own account."""
        record = env.sudo()["core.parameters"].search([], limit=1, order="id asc")
        if not record:
            return False
        return record.read(["allow_registration"])[0].get("allow_registration") is True

