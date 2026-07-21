"""Alycante ORM public API."""

from types import ModuleType

from alycante.exceptions import ValidationError
from alycante.orm.environments import Environment
from alycante.orm.models import Model, MetaModel, ModelRegistry, registry
from alycante.orm.tables import TableManager, init_registry
from alycante.orm import fields as _fields
from alycante.orm.fields import (
    Field,
    InListRule,
    MaxLengthRule,
    RequiredRule,
    Rule,
    UniqueRule,
)
from alycante.orm.fields_boolean import Boolean
from alycante.orm.fields_temporal import Date, Datetime, Time
from alycante.orm.fields_numerics import Float, Integer
from alycante.orm.fields_selection import Selection
from alycante.orm.fields_textual import Text, Char
from alycante.orm.fields_richtext import Html, Markdown
from alycante.orm.fields_relational import One2One, One2Many, Many2One, Many2Many


class _FieldsNamespace(ModuleType):
    """Namespace exposing ``fields.Char(...)`` style field constructors."""

    Char = Char
    Text = Text
    Html = Html
    Markdown = Markdown
    Integer = Integer
    Float = Float
    Boolean = Boolean
    Date = Date
    Datetime = Datetime
    Time = Time
    Selection = Selection
    Field = Field
    Rule = Rule
    RequiredRule = RequiredRule
    MaxLengthRule = MaxLengthRule
    InListRule = InListRule
    UniqueRule = UniqueRule
    One2One = One2One
    One2Many = One2Many
    Many2One = Many2One
    Many2Many = Many2Many


fields = _FieldsNamespace("alycante.orm.fields")
fields.__doc__ = _fields.__doc__

__all__ = [
    "Boolean",
    "Char",
    "Date",
    "Datetime",
    "Date",
    "Time",
    "Environment",
    "Float",
    "Integer",
    "Model",
    "Selection",
    "TableManager",
    "Text",
    "Html",
    "Markdown",
    "One2One",
    "One2Many",
    "Many2One",
    "Many2Many",
    "ValidationError",
    "fields",
    "init_registry",
]
