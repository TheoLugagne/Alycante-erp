from alycante.orm import Model, fields


class SlashCommand(Model):
    _name = "document.slash.command"
    _description = "Editor slash command"
    _order = "sequence, id"

    title = fields.Char(required=True)
    description = fields.Char(required=True)
    keywords = fields.Char()
    target_content_type = fields.Selection([
        ("all", "All"),
        ("html", "HTML"),
        ("markdown", "Markdown"),
        ("text", "Text"),
    ], required=True, default="all")
    action_key = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
