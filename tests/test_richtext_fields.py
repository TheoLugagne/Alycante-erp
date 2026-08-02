"""Tests for Html and Markdown ORM field types."""

from __future__ import annotations

from alycante.http.metadata import introspect_model_fields
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry
from alycante.tools.html_sanitize import sanitize_html


def test_sanitize_html_strips_script_tags() -> None:
    dirty = '<p>Hello</p><script>alert("xss")</script>'
    clean = sanitize_html(dirty)
    assert "<script" not in clean
    assert "Hello" in clean


def test_sanitize_html_strips_event_handlers() -> None:
    dirty = '<p onclick="alert(1)">Click me</p>'
    clean = sanitize_html(dirty)
    assert "onclick" not in clean
    assert "Click me" in clean


def test_sanitize_html_strips_javascript_urls() -> None:
    dirty = '<a href="javascript:alert(1)">bad link</a>'
    clean = sanitize_html(dirty)
    assert "javascript:" not in clean


def test_sanitize_html_preserves_safe_markup() -> None:
    safe = "<h1>Title</h1><p><strong>Bold</strong> and <em>italic</em></p>"
    assert sanitize_html(safe) == safe


def test_sanitize_html_preserves_workspace_markup() -> None:
    safe = (
        '<a href="#" data-wikilink="Home">Home</a>'
        '<span data-page-mention="Tasks">@Tasks</span>'
        '<div data-embedded-database-id="12" contenteditable="false"></div>'
        '<ul data-type="taskList"><li data-type="taskItem" data-checked="false"><p>Task</p></li></ul>'
        '<details class="workspace-toggle"><summary>Toggle</summary><p>Hidden</p></details>'
    )
    assert sanitize_html(safe) == safe


def test_html_convert_to_column_sanitizes_on_write() -> None:
    field = fields.Html()
    stored = field.convert_to_column(
        '<p>Safe</p><script>alert("xss")</script>'
        '<a href="javascript:evil()">x</a>'
        '<img src=x onerror=alert(1)>'
    )
    assert stored is not None
    assert "<script" not in stored
    assert "javascript:" not in stored
    assert "onerror" not in stored
    assert "Safe" in stored


def test_html_convert_to_column_returns_none_for_none() -> None:
    field = fields.Html()
    assert field.convert_to_column(None) is None


def test_html_convert_to_record_returns_plain_string() -> None:
    field = fields.Html()
    assert field.convert_to_record("<p>Stored HTML</p>") == "<p>Stored HTML</p>"


def test_markdown_convert_to_column_stores_source_unchanged() -> None:
    field = fields.Markdown()
    source = "# Title\n\n**Bold** and `<script>alert(1)</script>`"
    assert field.convert_to_column(source) == source


def test_markdown_convert_to_record_returns_plain_string() -> None:
    field = fields.Markdown()
    source = "## Heading\n\n- item"
    assert field.convert_to_record(source) == source


def test_metadata_exposes_html_and_markdown_types() -> None:
    import django

    django.setup()

    reg = ModelRegistry()

    class Article(Model):
        _name = "test.article"
        _registry = reg

        body_html = fields.Html(string="Body (HTML)")
        body_md = fields.Markdown(string="Body (Markdown)")

    metadata = {field["name"]: field for field in introspect_model_fields(Article)}
    assert metadata["body_html"]["type"] == "html"
    assert metadata["body_md"]["type"] == "markdown"
