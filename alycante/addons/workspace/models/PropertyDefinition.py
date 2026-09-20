from alycante.addons.workspace.access import WorkspaceScopedAccess
from alycante.orm import Model, fields


class PropertyDefinition(WorkspaceScopedAccess, Model):
    _name = "workspace.property.definition"
    _description = "Workspace Property Definition"

    workspace_id = fields.Many2One(
        "workspace.workspace",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(required=True)
    property_type = fields.Selection(
        [
            ("text", "Text"),
            ("number", "Number"),
            ("date", "Date"),
            ("select", "Select"),
            ("checkbox", "Checkbox"),
            ("user", "User"),
        ],
        required=True,
    )
    options = fields.Text(string="Options (JSON)")
    sequence = fields.Integer(default=10)
    value_ids = fields.One2Many("workspace.property.value", inverse="property_id")
