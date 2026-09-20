from alycante.addons.workspace.access import WorkspaceScopedAccess
from alycante.orm import Model, fields


class Workspace(WorkspaceScopedAccess, Model):
    _name = "workspace.workspace"
    _description = "Workspace"

    name = fields.Char(required=True)
    description = fields.Text()
    page_ids = fields.One2Many("document.document", inverse="workspace_id")
    property_definition_ids = fields.One2Many(
        "workspace.property.definition",
        inverse="workspace_id",
    )
    template_ids = fields.One2Many("workspace.template", inverse="workspace_id")
