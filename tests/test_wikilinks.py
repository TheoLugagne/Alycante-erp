from unittest.mock import MagicMock

from alycante.tools.wikilinks import (
    extract_linked_page_names,
    extract_page_mentions_from_markdown,
    extract_wikilinks_from_markdown,
    resolve_page_name_to_id,
    sync_document_links,
)


def test_extract_wikilinks_from_markdown() -> None:
    content = "See [[Home]] and [[About|About us]] plus @Tasks"
    assert extract_wikilinks_from_markdown(content) == ["Home", "About"]
    assert extract_page_mentions_from_markdown(content) == ["Tasks"]


def test_extract_linked_page_names_from_html() -> None:
    content = '<p><a href="#" data-wikilink="Home">Home</a> <span data-page-mention="Tasks">@Tasks</span></p>'
    assert extract_linked_page_names(content, "html") == ["Home", "Tasks"]


def test_extract_linked_page_names_from_html_plain_wikilinks() -> None:
    content = "<p>See [[Target]] and @Mention for details.</p>"
    assert extract_linked_page_names(content, "html") == ["Mention", "Target"]


def test_resolve_page_name_to_id_is_case_insensitive() -> None:
    pages = [{"id": 5, "name": "Home Page"}]
    assert resolve_page_name_to_id("home page", pages) == 5
    assert resolve_page_name_to_id("Missing", pages) is None


def test_sync_document_links_creates_and_removes_links() -> None:
    document = MagicMock()
    document.exists.return_value = document
    document.read.return_value = [
        {
            "content_type": "markdown",
            "content_html": "",
            "content_markdown": "Go to [[Target]] and @Mention",
            "content_text": "",
            "workspace_id": 1,
        }
    ]

    pages = MagicMock()
    pages.read.return_value = [
        {"id": 10, "name": "Source"},
        {"id": 20, "name": "Target"},
        {"id": 30, "name": "Mention"},
    ]

    existing = MagicMock()
    existing.read.return_value = [
        {"id": 100, "target_id": 99},
        {"id": 101, "target_id": 20},
    ]
    stale = MagicMock()
    kept = MagicMock()

    Link = MagicMock()
    Link.search.side_effect = [
        existing,
    ]
    Link.browse.side_effect = lambda link_id: stale if link_id == 100 else kept

    env = MagicMock()
    env.__getitem__.side_effect = lambda key: {
        "document.document": MagicMock(
            browse=MagicMock(return_value=document),
            search=MagicMock(return_value=pages),
        ),
        "workspace.link": Link,
    }[key]

    sync_document_links(env, 10)

    stale.unlink.assert_called_once()
    Link.create.assert_called_once_with(
        {
            "source_id": 10,
            "target_id": 30,
            "link_type": "wikilink",
        }
    )


def test_sync_document_links_clears_links_without_workspace() -> None:
    document = MagicMock()
    document.exists.return_value = document
    document.read.return_value = [
        {
            "content_type": "markdown",
            "content_html": "",
            "content_markdown": "[[Target]]",
            "content_text": "",
            "workspace_id": None,
        }
    ]

    existing = MagicMock()
    Link = MagicMock()
    Link.search.return_value = existing

    env = MagicMock()
    env.__getitem__.side_effect = lambda key: {
        "document.document": MagicMock(browse=MagicMock(return_value=document)),
        "workspace.link": Link,
    }[key]

    sync_document_links(env, 10)

    existing.unlink.assert_called_once()
    Link.create.assert_not_called()
