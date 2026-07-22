from alycante.orm import Model, fields


class Template(Model):
    _name = "workspace.template"
    _description = "Workspace Page Template"

    workspace_id = fields.Many2One(
        "workspace.workspace",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(required=True)
    description = fields.Text()
    source_document_id = fields.Many2One(
        "document.document",
        ondelete="set null",
    )
    is_default = fields.Boolean(default=False)
