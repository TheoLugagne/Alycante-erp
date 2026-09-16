from alycante.orm import Model, fields

class Document(Model):
    _name = "document.document"
    _description = "Document"

    name = fields.Char(required=True)
    content_type = fields.Selection([
        ("html", "HTML"),
        ("markdown", "Markdown"),
        ("text", "Text"),
    ], required=True)

    content_html = fields.Html(filestore="content_location")
    content_markdown = fields.Markdown(filestore="content_location")
    content_text = fields.Text(filestore="content_location")
    content_location = fields.Char(readonly=True, index=True)
