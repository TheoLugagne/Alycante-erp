from alycante.orm import Model, fields


class Employee(Model):
    _name = "demo.employee"
    _description = "Employee"
    _inherits = {"demo.contact": "contact_id"}

    contact_id = fields.Many2One("demo.contact", required=True, ondelete="cascade")
    department = fields.Char()
