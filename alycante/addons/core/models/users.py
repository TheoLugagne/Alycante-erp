from alycante.models import Model
from alycante.fields import fields

class CoreUsers(Model):
    _name = "core.users"
    _description = "Users"

    name = fields.Char(string="Name")
    email = fields.Char(string="Email")
    password = fields.Char(string="Password")
    is_active = fields.Boolean(string="Is Active")
    is_superuser = fields.Boolean(string="Is Superuser")
