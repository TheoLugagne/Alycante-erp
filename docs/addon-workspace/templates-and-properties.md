# Workspace Page Templates & Custom Properties

## Purpose & Scope

The `workspace` addon supports reusable page templates (`workspace.template`)—both global and workspace-specific—for creating new workspace pages, and a typed EAV (Entity-Attribute-Value) custom property system (`workspace.property.definition` and `workspace.property.value`) that displays editable metadata fields in the right-hand `PropertyPanel` and summary badges in `WorkspacePageHeader`.

## Key Files & Symbols

- `alycante/addons/workspace/models/Template.py` — `Template` (`_name = "workspace.template"`, inherits `WorkspaceScopedAccess, Model`): Template metadata and `_validate_template_row` invariant checks.
- `alycante/addons/workspace/data/templates.yaml` — Seeds 3 template source `document.document` records (`is_template: true`) and 3 global default `workspace.template` records (`blank_markdown_page`, `blank_html_page`, `blank_text_page`).
- `alycante/addons/workspace/models/PropertyDefinition.py` — `PropertyDefinition` (`_name = "workspace.property.definition"`, inherits `WorkspaceScopedAccess, Model`): Defines workspace property schema (`name`, `property_type`, `options`, `sequence`).
- `alycante/addons/workspace/models/PropertyValue.py` — `PropertyValue` (`_name = "workspace.property.value"`, inherits `WorkspaceScopedAccess, Model`): Stores per-document property values across typed columns (`value_text`, `value_number`, `value_date`, `value_bool`, `value_user_id`).
- `alycante/addons/workspace/controllers/workspace_api.py` — `WorkspaceTemplatesView`, `WorkspaceCreatePageView`, `WorkspacePropertiesView`, `_content_values_from_template`, `_document_properties_payload`, `_extract_property_value`, `_value_fields_for_property`, `_copy_property_values`.
- `alycante/addons/workspace/views/TemplatePicker.tsx` — `TemplatePicker`: Modal dialog opened when creating a new page in `WorkspaceBrowser`.
- `alycante/addons/workspace/views/TemplateForm.tsx` & `TemplateList.tsx` — Admin CRUD views for `workspace.template` (`/workspace/templates`).
- `alycante/addons/workspace/views/PropertyDefinitionForm.tsx`, `PropertyDefinitionCreate.tsx`, `PropertyDefinitionList.tsx` — Admin CRUD views for `workspace.property.definition` (`/workspace/property-definitions`).
- `frontend/src/core/components/PropertyPanel/PropertyPanel.tsx` — `PropertyPanel`, `propertyBadges`: Right-sidebar property editor and header badge formatter.

## Architecture & Data Flow

1. **Page Templates (`workspace.template`)**:
   - Fields:
     - `workspace_id` (`Many2One("workspace.workspace", ondelete="cascade")`)
     - `name` (`Char(required=True)`), `description` (`Text()`)
     - `source_document_id` (`Many2One("document.document", required=True, ondelete="set null")`)
     - `is_default` (`Boolean(default=False)`), `is_global` (`Boolean(default=False)`)
   - **Validation Invariants (`Template._validate_template_row`)**:
     - Enforced on both `create` and `_on_write` (merging existing row values with `vals`):
       1. If `is_global` is truthy, `workspace_id` MUST be `None` (`ValidationError("Global templates cannot belong to a workspace.")`).
       2. If `is_global` is falsy, `workspace_id` MUST NOT be `None` (`ValidationError("Workspace is required for non-global templates.")`).
       3. `source_document_id` must exist and have `is_template == True` (`ValidationError("Template source documents must be marked as templates.")`).
   - **Creating a Page from a Template**:
     - `GET /api/workspace/workspaces/<wid>/templates/` returns templates where `workspace_id = wid` OR `is_global = True`, ordered by `is_default desc, is_global desc, name asc, id asc`.
     - In `WorkspaceBrowser`, clicking `+` opens `TemplatePicker.tsx`, which pre-selects the first `is_default` template.
     - Confirming calls `POST /api/workspace/workspaces/<wid>/pages/` with `template_id` and `parent_id`.
     - `WorkspaceCreatePageView` verifies the template is global or belongs to `wid`, reads `source_document_id` via `_content_values_from_template` (re-verifying `source_row.get("is_template")`), copies `content_type`, `content_html`, `content_markdown`, `content_text`, and `icon` into the new `document.document` (`is_template=False`), and copies any `workspace.property.value` rows from the template source document via `_copy_property_values`.
2. **Custom Properties (`workspace.property.definition` & `workspace.property.value`)**:
   - `workspace.property.definition` defines a property for a workspace:
     - `property_type`: Selection of `"text"`, `"number"`, `"date"`, `"select"`, `"checkbox"`, `"user"`.
     - `options`: JSON string (`fields.Text(string="Options (JSON)")`), parsed by `_parse_json_field` for `"select"` options (either an array of strings `["Draft", "Final"]` or `[{ "value": "...", "label": "..." }]`).
     - `sequence`: Display sort order (`Integer(default=10)`).
   - `workspace.property.value` stores a single property's value for a `document_id` + `property_id` using typed columns:
     - `_value_fields_for_property(property_type, value)` in `workspace_api.py` resets all 5 value columns to `None` and populates only the column matching `property_type`:
       - `"number"` → `value_number = float(value)`
       - `"date"` → `value_date = value`
       - `"checkbox"` → `value_bool = bool(value)`
       - `"user"` → `value_user_id = int(value)`
       - `"text"` or `"select"` → `value_text = str(value)`
     - `_extract_property_value(property_type, row)` reads the corresponding typed column back (formatting `datetime` objects on `value_date` as ISO date strings).
   - **Reading & Updating Properties (`GET` / `PATCH /api/workspace/documents/<id>/properties/`)**:
     - `GET` returns all definitions for the document's workspace ordered by `sequence asc, id asc`, joined with the document's `workspace.property.value` rows.
     - `PATCH` accepts `{"values": [{"property_id": ..., "value": ...}]}`. If `value` is `None` or `""`, any existing `workspace.property.value` row for `(document_id, property_id)` is unlinked; otherwise it is updated or created.
3. **Frontend Rendering (`PropertyPanel.tsx` & `WorkspacePageHeader.tsx`)**:
   - `WorkspaceMainPanel` maintains local `propertyDraft` state as the user edits inputs in `PropertyPanel` and persists changes when the user clicks **Save** (`handlePropertySave`).
   - `WorkspacePageHeader` calls `propertyBadges(mergedProperties)` to render inline header chips (`"<Name>: <Value>"`) for all properties with non-empty, non-`false` values.

## Invariants & Gotchas

- **Marking a Source Document as Template**: Before creating a `workspace.template` pointing to a `document.document`, that document MUST have `is_template = True` (toggled via the `"Use as page template"` checkbox `DocumentTemplateToggle` in `WorkspaceDocumentPanel` or seeded in YAML). Otherwise `Template._validate_template_row` raises `ValidationError`.
- **Mutual Exclusivity of `is_global` and `workspace_id`**: A template cannot have both `is_global=True` and a `workspace_id`, nor `is_global=False` and `workspace_id=None`.
- **Empty Property Values Delete the `workspace.property.value` Row**: Sending `value: null` or `value: ""` in `PATCH /properties/` unlinks the `workspace.property.value` row rather than storing an empty string.

## How to Extend or Modify

- **Adding a New Property Type**:
  1. Add the selection tuple `(key, label)` to `PropertyDefinition.property_type` in `alycante/addons/workspace/models/PropertyDefinition.py`.
  2. Add a column to `PropertyValue` in `alycante/addons/workspace/models/PropertyValue.py` (or reuse `value_text`) and update `PROPERTY_VALUE_FIELDS`, `_extract_property_value`, `_value_fields_for_property`, and `_copy_property_values` in `alycante/addons/workspace/controllers/workspace_api.py`.
  3. Update `PropertyField` in `frontend/src/core/components/PropertyPanel/PropertyPanel.tsx` to render the appropriate input control.
