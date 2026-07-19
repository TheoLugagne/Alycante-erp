"""Translation helpers for Alycante API and ORM layers."""

from __future__ import annotations

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _lazy


def translate(value: str | None) -> str | None:
    """Translate a user-facing string for the active request locale."""
    if value is None:
        return None
    return _(value)


def translate_actions(actions: list[dict]) -> list[dict]:
    """Translate action labels and confirmation prompts."""
    translated: list[dict] = []
    for action in actions:
        payload = dict(action)
        label = payload.get("label")
        if isinstance(label, str):
            payload["label"] = _(label)
        confirm = payload.get("confirm")
        if isinstance(confirm, str):
            payload["confirm"] = _(confirm)
        translated.append(payload)
    return translated


__all__ = ["_", "_lazy", "translate", "translate_actions"]
