from alycante.orm import Model, fields

class Contact(Model):
    _name = "demo.contact"
    _description = "Contact"

    name = fields.Char(required=True)
    email = fields.Char()