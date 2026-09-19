from alycante.orm import Model, fields


class Tag(Model):
    _name = "project.tag"
    _description = "Project Tag"

    name = fields.Char(required=True)
    color = fields.Char(string="Color")
    project_ids = fields.Many2Many(
        "project.project",
        relation="project_project_tag_ids_rel",
        string="Projects",
    )
