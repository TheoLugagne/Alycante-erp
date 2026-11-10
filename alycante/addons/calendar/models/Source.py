from __future__ import annotations

from alycante.orm import Model, fields


class Source(Model):
    _name = "calendar.source"
    _description = "Calendar Source"
    _order = "name, id"

    name = fields.Char(required=True, string="Name")
    url = fields.Char(required=True, string="URL")
    active = fields.Boolean(default=True, string="Active")
    last_sync = fields.Datetime(string="Last Sync")
    last_error = fields.Text(string="Last Error")
    event_ids = fields.One2Many(
        "calendar.event",
        inverse="source_id",
        string="Events",
    )
