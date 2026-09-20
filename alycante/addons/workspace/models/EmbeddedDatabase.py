from alycante.addons.workspace.access import WorkspaceScopedAccess
from alycante.orm import Model, fields


class EmbeddedDatabase(WorkspaceScopedAccess, Model):
    _name = "workspace.embedded.database"
    _description = "Embedded Database Block"

    document_id = fields.Many2One(
        "document.document",
        required=True,
        ondelete="cascade",
        index=True,
    )
    model_name = fields.Char(required=True)
    view_type = fields.Selection(
        [
            ("table", "Table"),
            ("kanban", "Kanban"),
        ],
        required=True,
        default="table",
    )
    fields_config = fields.Text(string="Fields Config (JSON)")
    domain = fields.Text(string="Domain (JSON)")
    sequence = fields.Integer(default=10)
