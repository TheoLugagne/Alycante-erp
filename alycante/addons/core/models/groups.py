from alycante.models import Model
from alycante.fields import fields

class CoreGroups(Model):
    _name = "core.groups"
    _description = "Groups"

    name = fields.Char(required=True)
    description = fields.Char(max_length=255)
    users = fields.Many2Many(model="core.users", string="Users")
    model_access = fields.One2Many(model="core.model.access", inverse="group_id", string="Model Access")