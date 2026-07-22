from alycante.orm import Model, fields


class WorkspaceProjectExtension(Model):
    _inherit = "workspace.workspace"
    _sequence = 10

    project_id = fields.Many2One(
        "project.project",
        string="Project",
        index=True,
        ondelete="set null",
    )
