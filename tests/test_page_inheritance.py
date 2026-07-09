"""Tests for multi-level page inheritance in alycante.http.pages."""

from __future__ import annotations

import pytest

from alycante.exceptions import AlycanteError
from alycante.http.pages import (
    PageDefinition,
    PageExtensionDefinition,
    _attach_extensions_to_pages,
    _extension_depth,
    _resolve_root_page_id,
)


def _page(
    page_id: str,
    *,
    inherit: str | None = None,
    addon: str = "test",
    sequence: int = 10,
) -> PageDefinition:
    return PageDefinition(
        page_id=page_id,
        addon=addon,
        type="list",
        path="/test",
        inherit=inherit,
        sequence=sequence,
    )


def test_resolve_root_page_id_for_multi_level_chain() -> None:
    pages_by_id = {
        "base.page": _page("base.page"),
        "base.mid": _page("base.mid", inherit="base.page"),
        "base.child": _page("base.child", inherit="base.mid"),
    }

    assert _resolve_root_page_id("base.child", pages_by_id) == "base.page"
    assert _resolve_root_page_id("base.mid", pages_by_id) == "base.page"
    assert _resolve_root_page_id("base.page", pages_by_id) == "base.page"


def test_extension_depth_counts_inheritance_hops() -> None:
    pages_by_id = {
        "base.page": _page("base.page"),
        "base.mid": _page("base.mid", inherit="base.page"),
        "base.child": _page("base.child", inherit="base.mid"),
    }

    assert _extension_depth(pages_by_id["base.page"], pages_by_id) == 0
    assert _extension_depth(pages_by_id["base.mid"], pages_by_id) == 1
    assert _extension_depth(pages_by_id["base.child"], pages_by_id) == 2


def test_resolve_root_page_id_detects_cycles() -> None:
    pages_by_id = {
        "page.a": _page("page.a", inherit="page.b"),
        "page.b": _page("page.b", inherit="page.a"),
    }

    with pytest.raises(AlycanteError, match="Circular page inheritance"):
        _resolve_root_page_id("page.a", pages_by_id)


def test_attach_extensions_to_pages_collects_transitive_extensions() -> None:
    base = _page("base.page")
    mid = _page("base.mid", inherit="base.page", addon="addon_a", sequence=5)
    child = _page("base.child", inherit="base.mid", addon="addon_b", sequence=20)

    pages_by_id = {
        "base.page": base,
        "base.mid": mid,
        "base.child": child,
    }
    base_pages = {"base.page": base}
    extensions = [mid, child]

    _attach_extensions_to_pages(base_pages, extensions, pages_by_id)

    assert [item.page_id for item in base.extensions] == ["base.mid", "base.child"]
    assert base.extensions[0] == PageExtensionDefinition(
        page_id="base.mid",
        addon="addon_a",
        inherit="base.page",
        component=None,
        sequence=5,
        depth=1,
    )
    assert base.extensions[1] == PageExtensionDefinition(
        page_id="base.child",
        addon="addon_b",
        inherit="base.page",
        component=None,
        sequence=20,
        depth=2,
    )


def test_attach_extensions_sorts_by_depth_then_sequence() -> None:
    base = _page("base.page")
    shallow_late = _page("ext.shallow", inherit="base.page", sequence=30)
    deep_early = _page("ext.deep", inherit="ext.shallow", sequence=5)
    shallow_early = _page("ext.other", inherit="base.page", sequence=10)

    pages_by_id = {
        "base.page": base,
        "ext.shallow": shallow_late,
        "ext.deep": deep_early,
        "ext.other": shallow_early,
    }
    base_pages = {"base.page": base}
    extensions = [shallow_late, deep_early, shallow_early]

    _attach_extensions_to_pages(base_pages, extensions, pages_by_id)

    assert [item.page_id for item in base.extensions] == [
        "ext.other",
        "ext.shallow",
        "ext.deep",
    ]
    assert [item.depth for item in base.extensions] == [1, 1, 2]
