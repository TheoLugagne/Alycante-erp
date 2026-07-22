"""Workspace business models."""

from .Workspace import Workspace
from .PropertyDefinition import PropertyDefinition
from .PropertyValue import PropertyValue
from .Template import Template
from .Link import Link
from .Favorite import Favorite
from .PageView import PageView
from .EmbeddedDatabase import EmbeddedDatabase
from .DocumentExtension import DocumentWorkspaceExtension


__all__ = [
    "DocumentWorkspaceExtension",
    "EmbeddedDatabase",
    "Favorite",
    "Link",
    "PageView",
    "PropertyDefinition",
    "PropertyValue",
    "Template",
    "Workspace",
]
