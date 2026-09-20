from alycante.addons.workspace.access import WorkspaceScopedAccess
from alycante.orm import Model, fields


class PropertyValue(WorkspaceScopedAccess, Model):
    _name = "workspace.property.value"
    _description = "Workspace Property Value"

    document_id = fields.Many2One(
        "document.document",
        required=True,
        ondelete="cascade",
        index=True,
    )
    property_id = fields.Many2One(
        "workspace.property.definition",
        required=True,
        ondelete="cascade",
        index=True,
    )
    value_text = fields.Text()
    value_number = fields.Float()
    value_date = fields.Date()
    value_bool = fields.Boolean()
    value_user_id = fields.Many2One("core.users", ondelete="set null")
