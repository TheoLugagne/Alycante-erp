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
    
    content_html = fields.Html(required=content_type == "html")
    content_markdown = fields.Markdown(required=content_type == "markdown")
    content_text = fields.Text(required=content_type == "text")
