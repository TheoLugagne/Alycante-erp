from alycante.orm import Model, fields


class ProjectWorkspaceExtension(Model):
    _inherit = "project.project"
    _sequence = 10

    workspace_ids = fields.One2Many(
        "workspace.workspace",
        inverse="project_id",
        string="Workspaces",
    )
