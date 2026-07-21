from alycante.orm import Model, fields


class ContactExtension(Model):
    _inherit = "demo.contact"
    _sequence = 10

    phone = fields.Char()
    notes = fields.Text()
    bio_html = fields.Html(string="Bio (HTML)")
    bio_md = fields.Markdown(string="Bio (Markdown)")

    @classmethod
    def _on_write(cls, recordset, vals):
        """Extension hook: runs after demo.contact write (chained with base hooks)."""
        if "phone" in vals and isinstance(vals["phone"], str):
            vals["phone"] = vals["phone"].strip()
