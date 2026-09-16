"""Selection field type."""

from __future__ import annotations

from typing import Any, Sequence

from alycante.orm.fields import Field, InListRule

SelectionList = Sequence[tuple[str, str] | str]


class Selection(Field):
    _type = "selection"
    _python_type = str

    def __init__(self, selection: SelectionList, **kwargs: Any) -> None:
        self.selection = self._normalize_selection(selection)
        super().__init__(**kwargs)
        self.rules.append(InListRule([key for key, _label in self.selection]))

    @staticmethod
    def _normalize_selection(selection: SelectionList) -> list[tuple[str, str]]:
        normalized: list[tuple[str, str]] = []
        for item in selection:
            if isinstance(item, str):
                normalized.append((item, item.replace("_", " ").title()))
            else:
                key, label = item
                normalized.append((key, label))
        return normalized

    @property
    def column_type(self) -> str:
        max_len = max((len(key) for key, _label in self.selection), default=1)
        return f"VARCHAR({max(max_len, 1)})"

    def selection_dict(self) -> dict[str, str]:
        return dict(self.selection)

    def copy(self, **overrides: Any) -> Selection:
        params = {
            "selection": self.selection,
            "string": self.string,
            "required": self.required,
            "readonly": self.readonly,
            "default": self.default,
            "index": self.index,
            "store": self.store,
            "compute": getattr(self, "compute", None),
            "rules": list(self.rules),
            "filestore": getattr(self, "filestore", None),
        }
        params.update(overrides)
        return type(self)(**params)

    def convert(self, value: Any) -> str | None:
        if value is None or value == "":
            return None
        return str(value)

    def convert_to_record(self, row_value: Any) -> str | None:
        if row_value is None:
            return None
        return str(row_value)

__all__ = [
    "Selection",
]