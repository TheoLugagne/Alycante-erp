"""Date field type."""

from __future__ import annotations

import datetime
from typing import Any

from alycante.exceptions import ValidationError
from alycante.orm.fields import Field


class Date(Field):
    _type = "date"
    _python_type = datetime.date

    @property
    def column_type(self) -> str:
        return "DATE"

    def convert(self, value: Any) -> datetime.date | None:
        if value is None or value == "":
            return None
        if isinstance(value, datetime.date) and not isinstance(value, datetime.datetime):
            return value
        if isinstance(value, datetime.datetime):
            return value.date()
        if isinstance(value, str):
            return datetime.date.fromisoformat(value)
        raise ValidationError(f"Invalid date value: {value!r}.")

    def convert_to_record(self, row_value: Any) -> datetime.date | None:
        if row_value is None:
            return None
        if isinstance(row_value, datetime.datetime):
            return row_value.date()
        if isinstance(row_value, datetime.date):
            return row_value
        if isinstance(row_value, str):
            return datetime.date.fromisoformat(row_value)
        raise ValidationError(f"Invalid date value from database: {row_value!r}.")

class Datetime(Field):
    _type = "datetime"
    _python_type = datetime.datetime

    @property
    def column_type(self) -> str:
        return "TIMESTAMP"

    def convert(self, value: Any) -> datetime.datetime | None:
        if value is None or value == "":
            return None
        if isinstance(value, datetime.datetime):
            return value
        if isinstance(value, datetime.date):
            return datetime.datetime.combine(value, datetime.time.min)
        if isinstance(value, str):
            normalized = value.replace("Z", "+00:00")
            return datetime.datetime.fromisoformat(normalized)
        raise ValidationError(f"Invalid datetime value: {value!r}.")

    def convert_to_record(self, row_value: Any) -> datetime.datetime | None:
        if row_value is None:
            return None
        if isinstance(row_value, datetime.datetime):
            return row_value
        if isinstance(row_value, datetime.date):
            return datetime.datetime.combine(row_value, datetime.time.min)
        if isinstance(row_value, str):
            normalized = row_value.replace("Z", "+00:00")
            return datetime.datetime.fromisoformat(normalized)
        raise ValidationError(f"Invalid datetime value from database: {row_value!r}.")

class Time(Field):
    _type = "time"
    _python_type = datetime.time

    @property
    def column_type(self) -> str:
        return "TIME"

    def convert(self, value: Any) -> datetime.time | None:
        if value is None or value == "":
            return None
        if isinstance(value, datetime.time):
            return value

    def convert_to_record(self, row_value: Any) -> datetime.time | None:
        if row_value is None:
            return None
        if isinstance(row_value, datetime.time):
            return row_value
        if isinstance(row_value, str):
            return datetime.time.fromisoformat(row_value)
        raise ValidationError(f"Invalid time value from database: {row_value!r}.")

__all__ = [
    "Date",
    "Datetime",
    "Time",
]