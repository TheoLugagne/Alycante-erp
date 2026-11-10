"""Page and menu definitions loaded from addon manifest declarations."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from alycante.exceptions import AlycanteError
from alycante.http.tsx_pages import (
    load_page_definitions_from_manifest,
    parse_calendar_config,
    parse_kanban_config,
)
from alycante.i18n import _, translate_actions
from alycante.modules.registry import _read_manifest, get_addon_root

if TYPE_CHECKING:
    from alycante.orm.environments import Environment

PAGE_TYPES = frozenset({"list", "form", "kanban", "calendar"})
MODEL_PAGE_TYPES = frozenset({"list", "form", "kanban", "calendar"})
COLLECTION_PAGE_TYPES = frozenset({"list", "kanban", "calendar"})
ACTION_TYPES = frozenset({"refresh", "navigate", "api", "custom"})
FIELD_SPEC_POSITIONS = frozenset({"left", "right", "full"})
_DEFAULT_TAB_SEQUENCE = 10


def _pluralize(name: str) -> str:
    if len(name) > 1 and name[-1] == "y" and name[-2] not in "aeiou":
        return f"{name[:-1]}ies"
    if name.endswith(("ss", "x", "z", "ch", "sh")):
        return f"{name}es"
    if name.endswith("s"):
        return name
    return f"{name}s"


def api_prefix_from_model(model_name: str) -> str:
    module, _, model = model_name.partition(".")
    if not module or not model:
        raise AlycanteError(
            f"Invalid model name {model_name!r}; expected format 'module.model'."
        )
    return f"{module}/{_pluralize(model)}"


def api_route_for_page(page_type: str, api_prefix: str) -> str | None:
    if page_type in COLLECTION_PAGE_TYPES:
        return f"/api/{api_prefix}/"
    if page_type == "form":
        return f"/api/{api_prefix}/<id>/"
    return None


@dataclass
class PageExtensionDefinition:
    page_id: str
    addon: str
    inherit: str
    component: str | None = None
    sequence: int = 10
    depth: int = 1

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "page_id": self.page_id,
            "addon": self.addon,
            "sequence": self.sequence,
            "depth": self.depth,
        }
        if self.component is not None:
            payload["component"] = self.component
        return payload


@dataclass
class PageDefinition:
    page_id: str
    addon: str
    type: str
    path: str
    name: str | None = None
    model: str | None = None
    component: str | None = None
    inherit: str | None = None
    sequence: int = 10
    fields: list[str] = field(default_factory=list)
    field_specs: list[dict[str, Any]] = field(default_factory=list)
    search: dict[str, str] = field(default_factory=dict)
    actions: list[dict[str, Any]] = field(default_factory=list)
    create: bool | None = None
    delete: bool | None = None
    api_prefix: str | None = None
    api_route: str | None = None
    kanban: dict[str, Any] | None = None
    calendar: dict[str, Any] | None = None
    tabs: list[dict[str, Any]] = field(default_factory=list)
    extensions: list[PageExtensionDefinition] = field(default_factory=list)

    @property
    def is_extension(self) -> bool:
        return self.inherit is not None

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "page_id": self.page_id,
            "type": self.type,
            "path": self.path,
            "addon": self.addon,
        }
        if self.name is not None:
            payload["name"] = _(self.name)
        if self.model is not None:
            payload["model"] = self.model
        if self.component is not None:
            payload["component"] = self.component
        if self.fields:
            payload["fields"] = list(self.fields)
        if self.field_specs:
            payload["field_specs"] = list(self.field_specs)
        if self.search:
            payload["search"] = dict(self.search)
        if self.actions:
            payload["actions"] = translate_actions(list(self.actions))
        if self.create is not None:
            payload["create"] = self.create
        if self.delete is not None:
            payload["delete"] = self.delete
        if self.api_prefix is not None:
            payload["api_prefix"] = self.api_prefix
        if self.api_route is not None:
            payload["api_route"] = self.api_route
        if self.kanban is not None:
            payload["kanban"] = dict(self.kanban)
        if self.calendar is not None:
            payload["calendar"] = dict(self.calendar)
        if self.tabs:
            payload["tabs"] = _translate_tabs(self.tabs)
        if self.extensions:
            payload["extensions"] = [extension.as_dict() for extension in self.extensions]
        return payload


@dataclass
class ViewMenuDefinition:
    entry_id: str
    addon: str
    name: str
    parent_id: str | None = None
    page: str | None = None
    sequence: int = 10


class PageRegistry:
    def __init__(self) -> None:
        self._pages: list[PageDefinition] = []
        self._by_id: dict[str, PageDefinition] = {}

    def register(self, page: PageDefinition) -> None:
        if page.page_id in self._by_id:
            raise AlycanteError(f"Page {page.page_id!r} is already registered.")
        self._pages.append(page)
        self._by_id[page.page_id] = page

    def get(self, page_id: str) -> PageDefinition:
        try:
            return self._by_id[page_id]
        except KeyError as exc:
            raise AlycanteError(f"Page {page_id!r} is not registered.") from exc

    def items(self) -> list[PageDefinition]:
        return list(self._pages)

    def clear(self) -> None:
        self._pages.clear()
        self._by_id.clear()

    def unregister_addon(self, addon: str) -> None:
        self._pages = [page for page in self._pages if page.addon != addon]
        self._by_id = {
            page_id: page for page_id, page in self._by_id.items() if page.addon != addon
        }

    def as_dicts(self) -> list[dict[str, Any]]:
        return [page.as_dict() for page in self.items()]


class PageExtensionRegistry:
    def __init__(self) -> None:
        self._by_parent: dict[str, list[PageExtensionDefinition]] = {}
        self._by_id: dict[str, PageExtensionDefinition] = {}

    def register(self, extension: PageExtensionDefinition) -> None:
        if extension.page_id in self._by_id:
            raise AlycanteError(
                f"Page extension {extension.page_id!r} is already registered."
            )
        self._by_id[extension.page_id] = extension
        self._by_parent.setdefault(extension.inherit, []).append(extension)

    def get(self, page_id: str) -> PageExtensionDefinition:
        try:
            return self._by_id[page_id]
        except KeyError as exc:
            raise AlycanteError(
                f"Page extension {page_id!r} is not registered."
            ) from exc

    def get_for_parent(self, parent_id: str) -> list[PageExtensionDefinition]:
        return sorted(
            self._by_parent.get(parent_id, []),
            key=lambda item: (item.depth, item.sequence, item.addon, item.page_id),
        )

    def clear(self) -> None:
        self._by_parent.clear()
        self._by_id.clear()

    def unregister_addon(self, addon: str) -> None:
        removed_ids = {
            page_id for page_id, extension in self._by_id.items() if extension.addon == addon
        }
        if not removed_ids:
            return
        for page_id in removed_ids:
            del self._by_id[page_id]
        for parent_id, extensions in list(self._by_parent.items()):
            filtered = [extension for extension in extensions if extension.addon != addon]
            if filtered:
                self._by_parent[parent_id] = filtered
            else:
                del self._by_parent[parent_id]


class ViewMenuRegistry:
    def __init__(self) -> None:
        self._entries: list[ViewMenuDefinition] = []
        self._by_id: dict[str, ViewMenuDefinition] = {}

    def register(self, entry: ViewMenuDefinition) -> None:
        if entry.entry_id in self._by_id:
            raise AlycanteError(f"View menu entry {entry.entry_id!r} is already registered.")
        self._entries.append(entry)
        self._by_id[entry.entry_id] = entry

    def get(self, entry_id: str) -> ViewMenuDefinition:
        try:
            return self._by_id[entry_id]
        except KeyError as exc:
            raise AlycanteError(
                f"View menu entry {entry_id!r} is not registered."
            ) from exc

    def items(self) -> list[ViewMenuDefinition]:
        return sorted(self._entries, key=lambda item: (item.sequence, item.entry_id))

    def clear(self) -> None:
        self._entries.clear()
        self._by_id.clear()

    def unregister_addon(self, addon: str) -> None:
        self._entries = [entry for entry in self._entries if entry.addon != addon]
        self._by_id = {
            entry_id: entry
            for entry_id, entry in self._by_id.items()
            if entry.addon != addon
        }


page_registry = PageRegistry()
page_extension_registry = PageExtensionRegistry()
view_menu_registry = ViewMenuRegistry()


def _require_mapping(
    raw: dict[str, Any],
    key: str,
    *,
    context: str,
) -> dict[str, Any]:
    value = raw.get(key)
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise AlycanteError(f"{context} must define {key!r} as a mapping.")
    return value


def _require_str(raw: dict[str, Any], key: str, *, context: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise AlycanteError(f"{context} must define a non-empty string {key!r}.")
    return value.strip()


def _parse_json_text(value: str | None) -> Any:
    if not value or not isinstance(value, str):
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return None


def _field_specs_from_config(fields_config: str | None) -> list[dict[str, Any]]:
    parsed = _parse_json_text(fields_config)
    if not isinstance(parsed, list):
        return []

    specs: list[dict[str, Any]] = []
    for item in parsed:
        if isinstance(item, str) and item.strip():
            specs.append({"name": item.strip()})
        elif isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip():
            specs.append(dict(item))
    return specs


def _fields_from_specs(field_specs: list[dict[str, Any]]) -> list[str]:
    names: list[str] = []
    for spec in field_specs:
        name = spec.get("name")
        if isinstance(name, str) and name.strip():
            names.append(name.strip())
    return names


def _parse_search_mapping(
    search_raw: dict[str, Any],
    *,
    context: str,
) -> dict[str, str]:
    search: dict[str, str] = {}
    for param, operator in search_raw.items():
        if not isinstance(param, str) or not param.strip():
            raise AlycanteError(
                f"{context} search keys must be non-empty strings."
            )
        if not isinstance(operator, str) or not operator.strip():
            raise AlycanteError(
                f"{context} search[{param!r}] must be a non-empty string."
            )
        search[param.strip()] = operator.strip()
    return search


def _validate_kanban_group_by_field(
    env: Environment,
    page: PageDefinition,
) -> None:
    if not page.kanban or not page.model:
        return

    from alycante.orm.fields_relational import Many2One
    from alycante.orm.fields_selection import Selection

    group_by = page.kanban["groupBy"]
    model_cls = env.registry[page.model]
    field = model_cls._fields.get(group_by)
    if field is None:
        raise AlycanteError(
            f"Page {page.page_id!r} kanban.groupBy {group_by!r} is not a field on "
            f"model {page.model!r}."
        )
    if not isinstance(field, (Selection, Many2One)):
        raise AlycanteError(
            f"Page {page.page_id!r} kanban.groupBy {group_by!r} must reference a "
            f"Selection or Many2One field on model {page.model!r}."
        )


def _calendar_model_field(env: Environment, page: PageDefinition, field_name: str) -> Any:
    model_cls = env.registry[page.model]
    field = model_cls._fields.get(field_name)
    if field is None:
        raise AlycanteError(
            f"Page {page.page_id!r} calendar field {field_name!r} is not a field on "
            f"model {page.model!r}."
        )
    return field


def _validate_calendar_fields(env: Environment, page: PageDefinition) -> None:
    calendar = page.calendar
    if not calendar or not page.model:
        return

    from alycante.orm.fields_relational import Many2One
    from alycante.orm.fields_selection import Selection
    from alycante.orm.fields_temporal import Date, Datetime
    from alycante.orm.fields_textual import Char

    date_start_name = calendar["dateStart"]
    date_start = _calendar_model_field(env, page, date_start_name)
    if not isinstance(date_start, (Date, Datetime)):
        raise AlycanteError(
            f"Page {page.page_id!r} calendar.dateStart {date_start_name!r} must "
            f"reference a Date or Datetime field on model {page.model!r}."
        )

    date_stop_name = calendar.get("dateStop")
    if isinstance(date_stop_name, str) and date_stop_name:
        date_stop = _calendar_model_field(env, page, date_stop_name)
        if not isinstance(date_stop, (Date, Datetime)):
            raise AlycanteError(
                f"Page {page.page_id!r} calendar.dateStop {date_stop_name!r} must "
                f"reference a Date or Datetime field on model {page.model!r}."
            )

    color_name = calendar.get("colorField")
    if isinstance(color_name, str) and color_name:
        color_field = _calendar_model_field(env, page, color_name)
        if not isinstance(color_field, (Many2One, Selection, Char)):
            raise AlycanteError(
                f"Page {page.page_id!r} calendar.colorField {color_name!r} must "
                f"reference a Many2One, Selection, or Char field on model {page.model!r}."
            )


def _parse_fields_and_specs(
    raw: dict[str, Any],
    *,
    context: str,
) -> tuple[list[str], list[dict[str, Any]]]:
    fields_raw = raw.get("fields", [])
    if fields_raw is None:
        fields_raw = []
    if not isinstance(fields_raw, list):
        raise AlycanteError(
            f"{context} must define 'fields' as a list of strings or field specs."
        )

    fields: list[str] = []
    field_specs: list[dict[str, Any]] = []
    for item in fields_raw:
        if isinstance(item, str) and item.strip():
            name = item.strip()
            fields.append(name)
            field_specs.append({"name": name})
        elif isinstance(item, dict):
            name = item.get("name")
            if not isinstance(name, str) or not name.strip():
                raise AlycanteError(
                    f"{context} field specs must include a non-empty string 'name'."
                )
            name = name.strip()
            _validate_field_spec_pos(item, context=context, name=name)
            _validate_field_spec_tab(item, context=context, name=name)
            _validate_field_spec_sequence(item, context=context, name=name)
            fields.append(name)
            field_specs.append(_normalized_field_spec(item))
        else:
            raise AlycanteError(
                f"{context} must define 'fields' as a list of strings or field specs."
            )
    return fields, field_specs


def _validate_field_spec_pos(
    item: dict[str, Any],
    *,
    context: str,
    name: str,
) -> None:
    if "pos" not in item:
        return
    pos = item["pos"]
    if pos not in FIELD_SPEC_POSITIONS:
        raise AlycanteError(
            f"{context} field {name!r} has invalid pos {pos!r}; "
            f"expected one of {sorted(FIELD_SPEC_POSITIONS)}."
        )


def _validate_field_spec_tab(
    item: dict[str, Any],
    *,
    context: str,
    name: str,
) -> None:
    if "tab" not in item:
        return
    tab = item["tab"]
    if not isinstance(tab, str) or not tab.strip():
        raise AlycanteError(
            f"{context} field {name!r} must define a non-empty string 'tab' when set."
        )


def _validate_field_spec_sequence(
    item: dict[str, Any],
    *,
    context: str,
    name: str,
) -> None:
    if "sequence" not in item:
        return
    sequence = item["sequence"]
    if type(sequence) is not int:
        raise AlycanteError(
            f"{context} field {name!r} has invalid sequence {sequence!r}; expected an integer."
        )


def _normalized_field_spec(item: dict[str, Any]) -> dict[str, Any]:
    spec = dict(item)
    tab = spec.get("tab")
    if isinstance(tab, str):
        spec["tab"] = tab.strip()
    return spec


def _tab_sequence(tab: dict[str, Any]) -> int:
    sequence = tab.get("sequence", _DEFAULT_TAB_SEQUENCE)
    if type(sequence) is not int:
        return _DEFAULT_TAB_SEQUENCE
    return sequence


def _sort_tabs(tabs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(tabs, key=_tab_sequence)


def _parse_tabs(raw: dict[str, Any], *, context: str) -> list[dict[str, Any]]:
    tabs_raw = raw.get("tabs", [])
    if tabs_raw is None:
        return []
    if not isinstance(tabs_raw, list):
        raise AlycanteError(f"{context} must define 'tabs' as a list.")

    tabs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in tabs_raw:
        if not isinstance(item, dict):
            raise AlycanteError(f"{context} tab entries must be mappings.")
        tab_id = item.get("id")
        label = item.get("label")
        if not isinstance(tab_id, str) or not tab_id.strip():
            raise AlycanteError(f"{context} tabs require a non-empty string 'id'.")
        if not isinstance(label, str) or not label.strip():
            raise AlycanteError(f"{context} tabs require a non-empty string 'label'.")
        tab_id = tab_id.strip()
        if tab_id in seen:
            raise AlycanteError(f"{context} tab id {tab_id!r} is duplicated.")
        seen.add(tab_id)
        tab: dict[str, Any] = {"id": tab_id, "label": label.strip()}
        if "sequence" in item:
            sequence = item["sequence"]
            if type(sequence) is not int:
                raise AlycanteError(
                    f"{context} tab {tab_id!r} has invalid sequence {sequence!r}; "
                    "expected an integer."
                )
            tab["sequence"] = sequence
        tabs.append(tab)
    return _sort_tabs(tabs)


def _translate_tabs(tabs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    translated: list[dict[str, Any]] = []
    for tab in tabs:
        payload = dict(tab)
        label = payload.get("label")
        if isinstance(label, str):
            payload["label"] = _(label)
        translated.append(payload)
    return translated


def _validate_field_tab_references(
    field_specs: list[dict[str, Any]],
    tabs: list[dict[str, Any]],
    *,
    context: str,
) -> None:
    tab_ids = {tab.get("id") for tab in tabs if isinstance(tab.get("id"), str)}
    for spec in field_specs:
        if "tab" not in spec:
            continue
        tab = spec.get("tab")
        name = spec.get("name")
        if tab not in tab_ids:
            raise AlycanteError(
                f"{context} field {name!r} references unknown tab {tab!r}."
            )


def _parse_actions(
    raw: dict[str, Any],
    *,
    context: str,
) -> list[dict[str, Any]]:
    actions_raw = raw.get("actions", [])
    if actions_raw is None:
        return []
    if not isinstance(actions_raw, list):
        raise AlycanteError(f"{context} must define 'actions' as a list.")

    actions: list[dict[str, Any]] = []
    for item in actions_raw:
        if not isinstance(item, dict):
            raise AlycanteError(f"{context} action entries must be mappings.")
        action_id = item.get("id")
        label = item.get("label")
        action_type = item.get("type")
        if not isinstance(action_id, str) or not action_id.strip():
            raise AlycanteError(f"{context} actions require a non-empty string 'id'.")
        if not isinstance(label, str) or not label.strip():
            raise AlycanteError(f"{context} actions require a non-empty string 'label'.")
        if not isinstance(action_type, str) or not action_type.strip():
            raise AlycanteError(f"{context} actions require a non-empty string 'type'.")
        if action_type.strip() not in ACTION_TYPES:
            raise AlycanteError(
                f"{context} action {action_id!r} has invalid type {action_type!r}; "
                f"expected one of {sorted(ACTION_TYPES)}."
            )
        actions.append(dict(item))
    return actions


def _parse_sequence(raw: dict[str, Any], *, context: str) -> int:
    sequence = raw.get("sequence", 10)
    if not isinstance(sequence, int):
        raise AlycanteError(f"{context} must define integer 'sequence'.")
    return sequence


def _parse_optional_str(raw: dict[str, Any], key: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise AlycanteError(f"Optional {key!r} must be a non-empty string when set.")
    return value.strip()


def _parse_page_type(
    raw: dict[str, Any],
    *,
    context: str,
    required: bool,
) -> str | None:
    if required:
        page_type = _require_str(raw, "type", context=context)
    else:
        page_type_raw = raw.get("type")
        if page_type_raw is None:
            return None
        if not isinstance(page_type_raw, str) or not page_type_raw.strip():
            raise AlycanteError(f"{context} must define string 'type' when set.")
        page_type = page_type_raw.strip()

    if page_type == "detail":
        page_type = "form"
    if page_type not in PAGE_TYPES:
        raise AlycanteError(
            f"{context} has invalid type {page_type!r}; "
            f"expected one of {sorted(PAGE_TYPES)}."
        )
    return page_type


def _build_page_definition(
    addon: str,
    raw: dict[str, Any],
    *,
    component: str | None = None,
    context: str,
) -> PageDefinition:
    page_id = _require_str(raw, "id", context=context)
    inherit = _parse_optional_str(raw, "inherit")
    sequence = _parse_sequence(raw, context=f"{context} {page_id!r}")

    if inherit is not None:
        page_type = _parse_page_type(raw, context=f"{context} {page_id!r}", required=False)

        path_raw = raw.get("path")
        if path_raw is None:
            path = ""
        elif not isinstance(path_raw, str) or not path_raw.strip():
            raise AlycanteError(
                f"{context} {page_id!r} must define string 'path' when set."
            )
        else:
            path = path_raw.strip()
    else:
        page_type = _parse_page_type(raw, context=f"{context} {page_id!r}", required=True)
        path = _require_str(raw, "path", context=context)

    name = raw.get("name")
    if name is not None and (not isinstance(name, str) or not name.strip()):
        raise AlycanteError(f"{context} {page_id!r} must define string 'name' when set.")

    model = raw.get("model")
    if model is not None and (not isinstance(model, str) or not model.strip()):
        raise AlycanteError(f"{context} {page_id!r} must define string 'model' when set.")

    page_context = f"{context} {page_id!r}"
    fields, field_specs = _parse_fields_and_specs(raw, context=page_context)
    tabs = _parse_tabs(raw, context=page_context)
    kanban = parse_kanban_config(raw, page_type=page_type or "", context=page_context)
    calendar = parse_calendar_config(raw, page_type=page_type or "", context=page_context)

    search_raw = _require_mapping(raw, "search", context=page_context)
    search = _parse_search_mapping(search_raw, context=page_context)
    actions = _parse_actions(raw, context=page_context)

    api_prefix = raw.get("api_prefix")
    if api_prefix is not None and (
        not isinstance(api_prefix, str) or not api_prefix.strip()
    ):
        raise AlycanteError(
            f"{context} {page_id!r} must define string 'api_prefix' when set."
        )

    api_route = raw.get("api_route")
    if api_route is not None and (
        not isinstance(api_route, str) or not api_route.strip()
    ):
        raise AlycanteError(
            f"{context} {page_id!r} must define string 'api_route' when set."
        )

    create = raw.get("create")
    if create is not None and not isinstance(create, bool):
        raise AlycanteError(
            f"{context} {page_id!r} must define boolean 'create' when set."
        )

    delete = raw.get("delete")
    if delete is not None and not isinstance(delete, bool):
        raise AlycanteError(
            f"{context} {page_id!r} must define boolean 'delete' when set."
        )

    resolved_api_prefix = api_prefix.strip() if isinstance(api_prefix, str) else None
    if resolved_api_prefix is None and model:
        resolved_api_prefix = api_prefix_from_model(model.strip())

    resolved_api_route = api_route.strip() if isinstance(api_route, str) else None
    if resolved_api_route is None and resolved_api_prefix and page_type:
        resolved_api_route = api_route_for_page(page_type, resolved_api_prefix)

    if page_type is None:
        page_type = ""

    if kanban is not None:
        kanban_field_names = {
            kanban["groupBy"],
            kanban["titleField"],
            *kanban["cardFields"],
        }
        for field_name in kanban_field_names:
            if field_name not in fields:
                fields.append(field_name)
                field_specs.append({"name": field_name})

    if calendar is not None:
        calendar_field_names = [calendar["dateStart"], calendar["titleField"]]
        for optional_key in ("dateStop", "colorField", "allDayField"):
            optional_name = calendar.get(optional_key)
            if isinstance(optional_name, str) and optional_name not in calendar_field_names:
                calendar_field_names.append(optional_name)
        for field_name in calendar_field_names:
            if field_name not in fields:
                fields.append(field_name)
                field_specs.append({"name": field_name})

    if inherit is None:
        _validate_field_tab_references(field_specs, tabs, context=page_context)

    return PageDefinition(
        page_id=page_id,
        addon=addon,
        type=page_type,
        path=path,
        name=name.strip() if isinstance(name, str) else None,
        model=model.strip() if isinstance(model, str) else None,
        component=component,
        inherit=inherit,
        sequence=sequence,
        fields=fields,
        field_specs=field_specs,
        search=search,
        actions=actions,
        create=create,
        delete=delete,
        api_prefix=resolved_api_prefix,
        api_route=resolved_api_route,
        kanban=kanban,
        calendar=calendar,
        tabs=tabs,
    )


def _resolve_root_page_id(
    page_id: str,
    pages_by_id: dict[str, PageDefinition],
    *,
    visiting: frozenset[str] | None = None,
) -> str:
    if visiting is None:
        visiting = frozenset()
    if page_id in visiting:
        raise AlycanteError(
            f"Circular page inheritance detected involving {page_id!r}."
        )

    page = pages_by_id.get(page_id)
    if page is None:
        raise AlycanteError(f"Page {page_id!r} is not registered.")

    if page.inherit is None:
        return page_id

    return _resolve_root_page_id(
        page.inherit,
        pages_by_id,
        visiting=visiting | frozenset({page_id}),
    )


def _extension_depth(
    extension: PageDefinition,
    pages_by_id: dict[str, PageDefinition],
) -> int:
    depth = 0
    current: PageDefinition | None = extension
    while current is not None and current.inherit is not None:
        depth += 1
        current = pages_by_id.get(current.inherit)
    return depth


def _extension_sort_key(
    extension: PageDefinition,
    pages_by_id: dict[str, PageDefinition],
) -> tuple[int, int, str, str]:
    return (
        _extension_depth(extension, pages_by_id),
        extension.sequence,
        extension.addon,
        extension.page_id,
    )


def _resolve_page_inheritance(
    extension: PageDefinition,
    pages_by_id: dict[str, PageDefinition],
) -> None:
    parent_id = extension.inherit
    if parent_id is None:
        return

    parent = pages_by_id.get(parent_id)
    if parent is None:
        raise AlycanteError(
            f"Page {extension.page_id!r} inherits unknown parent {parent_id!r}."
        )

    if not extension.type:
        extension.type = parent.type
    if not extension.path:
        extension.path = parent.path
    if extension.model is None and parent.model is not None:
        extension.model = parent.model
    if extension.name is None and parent.name is not None:
        extension.name = parent.name
    if extension.api_prefix is None and parent.api_prefix is not None:
        extension.api_prefix = parent.api_prefix
    if extension.api_route is None and parent.api_route is not None:
        extension.api_route = parent.api_route

    if not extension.type:
        raise AlycanteError(f"Page {extension.page_id!r} requires 'type' or inheritable type.")
    if extension.type == "detail":
        extension.type = "form"
    if extension.type not in PAGE_TYPES:
        raise AlycanteError(
            f"Page {extension.page_id!r} has invalid type {extension.type!r}; "
            f"expected one of {sorted(PAGE_TYPES)}."
        )


def _merge_extension_metadata(
    parent: PageDefinition,
    extensions: list[PageDefinition],
    *,
    pages_by_id: dict[str, PageDefinition],
) -> None:
    sorted_extensions = sorted(
        extensions,
        key=lambda item: _extension_sort_key(item, pages_by_id),
    )
    field_names = list(parent.fields)
    field_name_set = set(field_names)
    field_specs = list(parent.field_specs)
    field_spec_names = {
        spec.get("name")
        for spec in field_specs
        if isinstance(spec.get("name"), str)
    }
    action_ids = {
        action.get("id")
        for action in parent.actions
        if isinstance(action.get("id"), str)
    }
    tabs = list(parent.tabs)
    tab_ids = {tab.get("id") for tab in tabs if isinstance(tab.get("id"), str)}

    for extension in sorted_extensions:
        for field_name in extension.fields:
            if field_name not in field_name_set:
                field_names.append(field_name)
                field_name_set.add(field_name)

        for spec in extension.field_specs:
            name = spec.get("name")
            if isinstance(name, str) and name.strip() and name not in field_spec_names:
                field_specs.append(dict(spec))
                field_spec_names.add(name)

        parent.search.update(extension.search)

        for action in extension.actions:
            action_id = action.get("id")
            if isinstance(action_id, str) and action_id not in action_ids:
                parent.actions.append(dict(action))
                action_ids.add(action_id)

        for tab in extension.tabs:
            tab_id = tab.get("id")
            if isinstance(tab_id, str) and tab_id not in tab_ids:
                tabs.append(dict(tab))
                tab_ids.add(tab_id)

    _validate_field_tab_references(
        field_specs,
        tabs,
        context=f"Page {parent.page_id!r}",
    )

    parent.fields = field_names
    parent.field_specs = field_specs
    parent.tabs = _sort_tabs(tabs)


def _attach_extensions_to_pages(
    base_pages: dict[str, PageDefinition],
    extensions: list[PageDefinition],
    pages_by_id: dict[str, PageDefinition],
) -> None:
    for extension in extensions:
        if extension.inherit is None:
            continue
        root_id = _resolve_root_page_id(extension.page_id, pages_by_id)
        root = pages_by_id[root_id]
        root.extensions = [
            item
            for item in root.extensions
            if item.page_id != extension.page_id
        ]
        root.extensions.append(
            PageExtensionDefinition(
                page_id=extension.page_id,
                addon=extension.addon,
                inherit=root_id,
                component=extension.component,
                sequence=extension.sequence,
                depth=_extension_depth(extension, pages_by_id),
            )
        )
        root.extensions.sort(
            key=lambda item: (item.depth, item.sequence, item.addon, item.page_id)
        )


def _parse_menu(addon: str, raw: dict[str, Any]) -> ViewMenuDefinition:
    if not isinstance(raw, dict):
        raise AlycanteError(f"Addon {addon!r} menu entry must be a mapping.")

    context = f"Addon {addon!r} menu"
    entry_id = _require_str(raw, "id", context=context)
    name = _require_str(raw, "name", context=context)

    parent_id = raw.get("parent_id")
    if parent_id is not None and (not isinstance(parent_id, str) or not parent_id.strip()):
        raise AlycanteError(f"{context} {entry_id!r} must define string 'parent_id' when set.")

    page = raw.get("page")
    if page is not None and (not isinstance(page, str) or not page.strip()):
        raise AlycanteError(f"{context} {entry_id!r} must define string 'page' when set.")

    sequence = raw.get("sequence", 10)
    if not isinstance(sequence, int):
        raise AlycanteError(f"{context} {entry_id!r} must define integer 'sequence'.")

    return ViewMenuDefinition(
        entry_id=entry_id,
        addon=addon,
        name=name,
        parent_id=parent_id.strip() if isinstance(parent_id, str) else None,
        page=page.strip() if isinstance(page, str) else None,
        sequence=sequence,
    )


def _parse_menus_list(addon_name: str, menus_raw: list[Any]) -> list[ViewMenuDefinition]:
    if not isinstance(menus_raw, list):
        raise AlycanteError(f"Addon {addon_name!r} menus must be a list.")
    return [_parse_menu(addon_name, item) for item in menus_raw]


def _load_menus_from_yaml_file(
    addon_name: str,
    menus_path: Path,
) -> list[ViewMenuDefinition]:
    if not menus_path.is_file():
        raise AlycanteError(
            f"Addon {addon_name!r} manifest menus file not found: {menus_path}."
        )

    try:
        raw = yaml.safe_load(menus_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise AlycanteError(f"Invalid YAML in {menus_path}: {exc}") from exc

    if raw is None:
        return []
    if isinstance(raw, list):
        return _parse_menus_list(addon_name, raw)
    if not isinstance(raw, dict):
        raise AlycanteError(
            f"{menus_path} must contain a YAML mapping or list at the root."
        )

    menus_raw = raw.get("menus", [])
    if menus_raw is None:
        menus_raw = []
    return _parse_menus_list(addon_name, menus_raw)


def load_menus_from_manifest(
    addon_name: str,
    menus_ref: str | list[Any] | dict[str, Any] | None,
) -> list[ViewMenuDefinition]:
    """Load menu entries from a manifest ``menus`` path, inline list, or mapping."""
    if menus_ref is None:
        return []

    if isinstance(menus_ref, str):
        if not menus_ref.strip():
            raise AlycanteError(
                f"Addon {addon_name!r} manifest 'menus' path must be a non-empty string."
            )
        menus_path = get_addon_root(addon_name) / menus_ref.strip()
        return _load_menus_from_yaml_file(addon_name, menus_path)

    if isinstance(menus_ref, list):
        return _parse_menus_list(addon_name, menus_ref)

    if isinstance(menus_ref, dict):
        menus_raw = menus_ref.get("menus", [])
        if menus_raw is None:
            menus_raw = []
        return _parse_menus_list(addon_name, menus_raw)

    raise AlycanteError(
        f"Addon {addon_name!r} manifest 'menus' must be a path string, list, or mapping."
    )


def _load_pages_from_manifest(
    addon_name: str,
    page_paths: list[str],
) -> list[PageDefinition]:
    pages: list[PageDefinition] = []
    for component, raw in load_page_definitions_from_manifest(addon_name, page_paths):
        context = f"Addon {addon_name!r} view {component!r}"
        pages.append(
            _build_page_definition(
                addon_name,
                raw,
                component=component,
                context=context,
            )
        )
    return pages


def _validate_references(
    pages: dict[str, PageDefinition],
    menus: dict[str, ViewMenuDefinition],
) -> None:
    for menu in menus.values():
        if menu.parent_id is not None and menu.parent_id not in menus:
            raise AlycanteError(
                f"Menu {menu.entry_id!r} references unknown parent {menu.parent_id!r}."
            )
        if menu.page is not None and menu.page not in pages:
            raise AlycanteError(
                f"Menu {menu.entry_id!r} references unknown page {menu.page!r}."
            )


def _search_from_db_config(search_config: str | None) -> dict[str, str] | None:
    parsed = _parse_json_text(search_config)
    if not isinstance(parsed, dict):
        return None
    search: dict[str, str] = {}
    for param, operator in parsed.items():
        if isinstance(param, str) and param.strip() and isinstance(operator, str) and operator.strip():
            search[param.strip()] = operator.strip()
    return search or None


def _actions_from_db_config(actions_config: str | None) -> list[dict[str, Any]] | None:
    parsed = _parse_json_text(actions_config)
    if not isinstance(parsed, list):
        return None
    actions = [dict(item) for item in parsed if isinstance(item, dict)]
    return actions or None


def _filter_page_fields_for_model(
    env: Environment,
    model_name: str | None,
    fields: list[str],
) -> list[str]:
    if not model_name or not fields:
        return fields
    from alycante.http.metadata import resolve_page_field_names

    model_cls = env.registry[model_name]
    return resolve_page_field_names(model_cls, fields)


def _apply_filtered_page_fields(
    env: Environment,
    page: PageDefinition,
) -> None:
    if not page.model:
        return
    from alycante.http.metadata import resolve_page_field_names

    if page.field_specs:
        source_specs = list(page.field_specs)
        source_fields = page.fields or _fields_from_specs(source_specs)
    else:
        source_fields = list(page.fields)
        source_specs = [{"name": name} for name in source_fields]

    model_cls = env.registry[page.model]
    filtered_set = set(_filter_page_fields_for_model(env, page.model, source_fields))

    kept_fields: list[str] = []
    kept_specs: list[dict[str, Any]] = []
    seen: set[str] = set()

    for spec in source_specs:
        name = spec.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        name = name.strip()
        for resolved in resolve_page_field_names(model_cls, [name]):
            if resolved in filtered_set and resolved not in seen:
                seen.add(resolved)
                kept_fields.append(resolved)
                kept_spec = dict(spec)
                if resolved != name:
                    kept_spec["name"] = resolved
                kept_specs.append(kept_spec)

    page.fields = kept_fields
    page.field_specs = kept_specs
    _validate_kanban_group_by_field(env, page)
    _validate_calendar_fields(env, page)


def _overlay_page_from_db(page: PageDefinition, row: dict[str, Any]) -> None:
    name = row.get("name")
    if isinstance(name, str) and name.strip():
        page.name = name.strip()

    path = row.get("path")
    if isinstance(path, str) and path.strip():
        page.path = path.strip()

    field_specs = _field_specs_from_config(row.get("fields_config"))
    if field_specs:
        page.field_specs = field_specs
        page.fields = _fields_from_specs(field_specs)

    search = _search_from_db_config(row.get("search_config"))
    if search is not None:
        page.search = search

    actions = _actions_from_db_config(row.get("actions_config"))
    if actions is not None:
        page.actions = actions

    api_prefix = row.get("api_prefix")
    if isinstance(api_prefix, str) and api_prefix.strip():
        page.api_prefix = api_prefix.strip()

    api_route = row.get("api_route")
    if isinstance(api_route, str) and api_route.strip():
        page.api_route = api_route.strip()


def _page_definition_from_db_row(
    row: dict[str, Any],
    *,
    model_names: dict[int, str],
) -> PageDefinition:
    page_id = row["page_id"]
    page_type_raw = row.get("page_type")
    if isinstance(page_type_raw, str) and page_type_raw.strip():
        page_type = page_type_raw.strip()
        if page_type in {"detail", "custom"}:
            page_type = "form" if page_type == "detail" else "list"
    else:
        page_type = "list"
    model_id = row.get("model_id")
    model_name = model_names.get(model_id) if model_id else None

    field_specs = _field_specs_from_config(row.get("fields_config"))
    search = _search_from_db_config(row.get("search_config")) or {}
    actions = _actions_from_db_config(row.get("actions_config")) or []

    api_prefix = row.get("api_prefix")
    if isinstance(api_prefix, str):
        api_prefix = api_prefix.strip() or None
    else:
        api_prefix = None

    api_route = row.get("api_route")
    if isinstance(api_route, str):
        api_route = api_route.strip() or None
    else:
        api_route = None

    if api_prefix is None and model_name:
        api_prefix = api_prefix_from_model(model_name)
    if api_route is None and api_prefix:
        api_route = api_route_for_page(page_type, api_prefix)

    component = row.get("component")
    if isinstance(component, str):
        component = component.strip() or None
    else:
        component = None

    addon_raw = row.get("addon")
    addon = addon_raw.strip() if isinstance(addon_raw, str) and addon_raw.strip() else ""

    path_raw = row.get("path")
    path = path_raw.strip() if isinstance(path_raw, str) and path_raw.strip() else "/"

    name = row.get("name")
    if isinstance(name, str):
        name = name.strip() or None
    else:
        name = None

    return PageDefinition(
        page_id=page_id,
        addon=addon,
        type=page_type,
        path=path,
        name=name,
        model=model_name,
        component=component,
        fields=_fields_from_specs(field_specs),
        field_specs=field_specs,
        search=search,
        actions=actions,
        api_prefix=api_prefix,
        api_route=api_route,
    )


def merge_db_pages(env: Environment) -> None:
    """Overlay ``core.page`` configuration onto the in-memory page registry."""
    CorePage = env["core.page"]
    CoreModel = env["core.model"]

    model_names: dict[int, str] = {}
    for model_record in CoreModel.search([]):
        rows = model_record.read(["name"])
        if rows and isinstance(rows[0].get("name"), str):
            model_names[model_record.id] = rows[0]["name"]

    registry_page_ids = {page.page_id for page in page_registry.items()}

    db_columns = [
        "page_id",
        "name",
        "page_type",
        "path",
        "addon",
        "component",
        "model_id",
        "fields_config",
        "search_config",
        "actions_config",
        "api_prefix",
        "api_route",
    ]

    for page_record in CorePage.search([]):
        rows = page_record.read(db_columns)
        if not rows:
            continue
        row = rows[0]
        page_id = row.get("page_id")
        if not isinstance(page_id, str) or not page_id.strip():
            continue
        page_id = page_id.strip()

        if page_id in registry_page_ids:
            page = page_registry.get(page_id)
            _overlay_page_from_db(page, row)
            _apply_filtered_page_fields(env, page)
            continue

        page = _page_definition_from_db_row(row, model_names=model_names)
        if page.model is not None and page.model not in env.registry:
            continue
        _apply_filtered_page_fields(env, page)
        page_registry.register(page)
        registry_page_ids.add(page_id)


def unregister_addon_from_view_registries(addon_name: str) -> None:
    """Remove one addon's pages, extensions, and view menus from in-memory registries."""
    page_registry.unregister_addon(addon_name)
    page_extension_registry.unregister_addon(addon_name)
    for page in page_registry.items():
        page.extensions = [
            extension
            for extension in page.extensions
            if extension.addon != addon_name
        ]
    view_menu_registry.unregister_addon(addon_name)


def load_addon_into_view_registries(
    addon_name: str,
    *,
    env: Environment | None = None,
    overlay_db: bool = False,
) -> None:
    """Load and register pages and menus for a single addon without clearing others."""
    manifest = _read_manifest(addon_name)

    pages_ref = manifest.get("pages", [])
    if pages_ref is None:
        pages_ref = []
    if not isinstance(pages_ref, list):
        raise AlycanteError(f"Addon {addon_name!r} manifest 'pages' must be a list.")

    addon_pages = _load_pages_from_manifest(addon_name, pages_ref)
    pages_by_id: dict[str, PageDefinition] = {
        page.page_id: page for page in page_registry.items()
    }
    for page in addon_pages:
        if page.page_id in pages_by_id:
            raise AlycanteError(
                f"Duplicate page id {page.page_id!r} "
                f"(addon {page.addon!r} conflicts with {pages_by_id[page.page_id].addon!r})."
            )
        pages_by_id[page.page_id] = page

    base_pages: dict[str, PageDefinition] = {}
    extension_pages: list[PageDefinition] = []
    for page in addon_pages:
        if page.is_extension:
            extension_pages.append(page)
        else:
            base_pages[page.page_id] = page

    for extension in extension_pages:
        _resolve_root_page_id(extension.page_id, pages_by_id)

    extension_pages.sort(key=lambda item: _extension_sort_key(item, pages_by_id))

    for extension in extension_pages:
        _resolve_page_inheritance(extension, pages_by_id)

    extensions_by_root: dict[str, list[PageDefinition]] = {}
    for extension in extension_pages:
        root_id = _resolve_root_page_id(extension.page_id, pages_by_id)
        extensions_by_root.setdefault(root_id, []).append(extension)

    for root_id, extensions in extensions_by_root.items():
        root = pages_by_id[root_id]
        _merge_extension_metadata(root, extensions, pages_by_id=pages_by_id)
        for extension in sorted(
            extensions,
            key=lambda item: _extension_sort_key(item, pages_by_id),
        ):
            page_extension_registry.register(
                PageExtensionDefinition(
                    page_id=extension.page_id,
                    addon=extension.addon,
                    inherit=root_id,
                    component=extension.component,
                    sequence=extension.sequence,
                    depth=_extension_depth(extension, pages_by_id),
                )
            )

    _attach_extensions_to_pages(base_pages, extension_pages, pages_by_id)

    for page in base_pages.values():
        if env is not None:
            _apply_filtered_page_fields(env, page)
        page_registry.register(page)

    menus_by_id = {entry.entry_id: entry for entry in view_menu_registry.items()}
    for menu in load_menus_from_manifest(addon_name, manifest.get("menus")):
        if menu.entry_id in menus_by_id:
            raise AlycanteError(
                f"Duplicate menu id {menu.entry_id!r} "
                f"(addon {menu.addon!r} conflicts with {menus_by_id[menu.entry_id].addon!r})."
            )
        view_menu_registry.register(menu)

    if env is not None and overlay_db:
        merge_db_pages(env)


def load_view_registries(
    addon_names: list[str],
    *,
    env: Environment | None = None,
    overlay_db: bool = False,
) -> None:
    """Load page and menu declarations declared in each addon manifest."""
    page_registry.clear()
    page_extension_registry.clear()
    view_menu_registry.clear()

    all_pages: list[PageDefinition] = []
    pages_by_id: dict[str, PageDefinition] = {}
    menus_by_id: dict[str, ViewMenuDefinition] = {}

    for addon_name in addon_names:
        manifest = _read_manifest(addon_name)

        pages_ref = manifest.get("pages", [])
        if pages_ref is None:
            pages_ref = []
        if not isinstance(pages_ref, list):
            raise AlycanteError(f"Addon {addon_name!r} manifest 'pages' must be a list.")

        for page in _load_pages_from_manifest(addon_name, pages_ref):
            if page.page_id in pages_by_id:
                raise AlycanteError(
                    f"Duplicate page id {page.page_id!r} "
                    f"(addon {page.addon!r} conflicts with {pages_by_id[page.page_id].addon!r})."
                )
            pages_by_id[page.page_id] = page
            all_pages.append(page)

        for menu in load_menus_from_manifest(addon_name, manifest.get("menus")):
            if menu.entry_id in menus_by_id:
                raise AlycanteError(
                    f"Duplicate menu id {menu.entry_id!r} "
                    f"(addon {menu.addon!r} conflicts with {menus_by_id[menu.entry_id].addon!r})."
                )
            menus_by_id[menu.entry_id] = menu
            view_menu_registry.register(menu)

    pages_by_id: dict[str, PageDefinition] = {}
    base_pages: dict[str, PageDefinition] = {}
    extension_pages: list[PageDefinition] = []
    for page in all_pages:
        pages_by_id[page.page_id] = page
        if page.is_extension:
            extension_pages.append(page)
        else:
            if page.page_id in base_pages:
                raise AlycanteError(
                    f"Duplicate base page id {page.page_id!r}."
                )
            base_pages[page.page_id] = page

    for extension in extension_pages:
        _resolve_root_page_id(extension.page_id, pages_by_id)

    extension_pages.sort(
        key=lambda item: _extension_sort_key(item, pages_by_id),
    )

    for extension in extension_pages:
        _resolve_page_inheritance(extension, pages_by_id)

    extensions_by_root: dict[str, list[PageDefinition]] = {}
    for extension in extension_pages:
        root_id = _resolve_root_page_id(extension.page_id, pages_by_id)
        extensions_by_root.setdefault(root_id, []).append(extension)

    for root_id, extensions in extensions_by_root.items():
        root = base_pages[root_id]
        _merge_extension_metadata(root, extensions, pages_by_id=pages_by_id)
        for extension in sorted(
            extensions,
            key=lambda item: _extension_sort_key(item, pages_by_id),
        ):
            page_extension_registry.register(
                PageExtensionDefinition(
                    page_id=extension.page_id,
                    addon=extension.addon,
                    inherit=root_id,
                    component=extension.component,
                    sequence=extension.sequence,
                    depth=_extension_depth(extension, pages_by_id),
                )
            )

    _attach_extensions_to_pages(base_pages, extension_pages, pages_by_id)

    for page in base_pages.values():
        page_registry.register(page)

    _validate_references(base_pages, menus_by_id)

    if env is not None and overlay_db:
        merge_db_pages(env)

    from alycante.http.styles import load_style_registries

    load_style_registries(addon_names)


__all__ = [
    "COLLECTION_PAGE_TYPES",
    "PageDefinition",
    "PageExtensionDefinition",
    "PageExtensionRegistry",
    "PageRegistry",
    "ViewMenuDefinition",
    "ViewMenuRegistry",
    "api_prefix_from_model",
    "api_route_for_page",
    "load_addon_into_view_registries",
    "load_menus_from_manifest",
    "load_view_registries",
    "merge_db_pages",
    "page_extension_registry",
    "page_registry",
    "unregister_addon_from_view_registries",
    "view_menu_registry",
]
