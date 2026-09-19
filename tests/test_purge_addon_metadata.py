"""Tests for addon metadata purge during module uninstall."""

from __future__ import annotations

from unittest.mock import MagicMock

from alycante.modules.metadata_sync import purge_addon_metadata


def test_purge_addon_metadata_unlinks_menus_before_pages() -> None:
    unlink_order: list[str] = []

    def make_record(kind: str, suffix: str) -> MagicMock:
        record = MagicMock(name=f"{kind}-{suffix}")
        record.unlink.side_effect = lambda _kind=kind, _suffix=suffix: unlink_order.append(
            f"{_kind}:{_suffix}"
        )
        return record

    env = MagicMock()
    menu_records = [make_record("menu", "1"), make_record("menu", "2")]
    page_records = [make_record("page", "1"), make_record("page", "2")]
    model_records = MagicMock()
    model_records.__iter__ = MagicMock(return_value=iter([]))
    model_records.__bool__ = MagicMock(return_value=False)

    CoreMenuEntry = MagicMock()
    CorePage = MagicMock()
    CoreModel = MagicMock()
    CoreField = MagicMock()

    CoreMenuEntry.search.return_value = menu_records
    CorePage.search.side_effect = [
        page_records,
        MagicMock(__iter__=MagicMock(return_value=iter([])), __bool__=MagicMock(return_value=False)),
    ]
    CoreModel.search.return_value = model_records
    CoreField.search.return_value = MagicMock(
        __iter__=MagicMock(return_value=iter([])),
        __bool__=MagicMock(return_value=False),
    )

    env.sudo.return_value = env
    env.__getitem__.side_effect = lambda name: {
        "core.menu.entry": CoreMenuEntry,
        "core.page": CorePage,
        "core.model": CoreModel,
        "core.field": CoreField,
        "core.module": MagicMock(search=MagicMock(return_value=MagicMock(id=7))),
    }[name]

    purge_addon_metadata(env, "demo")

    assert unlink_order == [
        "menu:1",
        "menu:2",
        "page:1",
        "page:2",
    ]
