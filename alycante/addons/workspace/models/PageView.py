from alycante.orm import Model, fields


class PageView(Model):
    _name = "workspace.page.view"
    _description = "Workspace Page View"

    user_id = fields.Many2One(
        "core.users",
        required=True,
        ondelete="cascade",
        index=True,
    )
    document_id = fields.Many2One(
        "document.document",
        required=True,
        ondelete="cascade",
        index=True,
    )
    last_viewed = fields.Datetime(required=True, index=True)
