# Fields and Filestore

## Purpose & Scope

This document details all scalar and rich-text field descriptors in `alycante/orm/`, the validation rule pipeline (`Rule` subclasses), server-side HTML sanitization (`sanitize_html`), and the content-addressed filestore architecture (`alycante/filestore.py` and `alycante/orm/filestore.py`).

## Key Files & Symbols

- `alycante/orm/fields.py` — `Field`, `Rule`, `RequiredRule`, `MaxLengthRule`, `InListRule`, `UniqueRule`, `DefaultFactory`.
- `alycante/orm/fields_textual.py` — `Char(max_length=None, *, password=False, **kwargs)`, `Text(**kwargs)`.
- `alycante/orm/fields_richtext.py` — `Html(**kwargs)`, `Markdown(**kwargs)`.
- `alycante/orm/fields_numerics.py` — `Integer(**kwargs)`, `Float(**kwargs)`.
- `alycante/orm/fields_boolean.py` — `Boolean(**kwargs)`.
- `alycante/orm/fields_temporal.py` — `Date(**kwargs)`, `Datetime(**kwargs)`, `Time(**kwargs)`.
- `alycante/orm/fields_selection.py` — `Selection(selection, **kwargs)`.
- `alycante/tools/html_sanitize.py` — `sanitize_html(value)`, `ALLOWED_TAGS`, `ALLOWED_ATTRIBUTES`, `ALLOWED_PROTOCOLS`.
- `alycante/tools/password.py` — `hash_password(raw)`, `verify_password(raw, encoded)`.
- `alycante/filestore.py` — `FileStore`, `checksum(data: bytes) -> str`, `get_data_dir() -> Path`, `get_filestore() -> FileStore`.
- `alycante/orm/filestore.py` — `is_filestore_field`, `is_filestore_location_field`, `location_column_names`, `persist_filestore_writes`, `explicit_filestore_locations`, `stored_filestore_location`, `hydrate_filestore_rows`, `release_unreferenced_locations`, `remaining_location_counts`, `compile_filestore_domain_leaf`, `validate_filestore_fields`, `migrate_legacy_filestore_columns`.

## Architecture & Data Flow

### Scalar & Rich-Text Field Descriptors

All fields are re-exported on the `alycante.orm.fields` namespace:

| Class | Module | `_type` | Python Type | PostgreSQL `column_type` | Special Options / Behavior |
|-------|--------|---------|-------------|--------------------------|----------------------------|
| `Char` | `fields_textual.py` | `"char"` | `str` | `VARCHAR(n)` or `VARCHAR` | `max_length: int \| None` (adds `MaxLengthRule`), `password: bool = False` (hashes with PBKDF2 in `convert_to_column` and returns `None` in `convert_to_record`; empty password on write is skipped in `_prepare_values`) |
| `Text` | `fields_textual.py` | `"text"` | `str` | `TEXT` | Multi-line plain text |
| `Html` | `fields_richtext.py` | `"html"` | `str` | `TEXT` | Calls `sanitize_html()` inside `convert_to_column()` before SQL or filestore write |
| `Markdown` | `fields_richtext.py` | `"markdown"` | `str` | `TEXT` | Raw Markdown source stored unchanged |
| `Integer` | `fields_numerics.py` | `"integer"` | `int` | `INTEGER` | Converts `""` or `None` to `None` |
| `Float` | `fields_numerics.py` | `"float"` | `float` | `DOUBLE PRECISION` | Converts `""` or `None` to `None` |
| `Boolean` | `fields_boolean.py` | `"boolean"` | `bool` | `BOOLEAN` | Parses `"0"`, `"false"`, `"no"`, `""` as `False` and `"1"`, `"true"`, `"yes"` as `True` |
| `Date` | `fields_temporal.py` | `"date"` | `datetime.date` | `DATE` | Accepts `date`, `datetime`, or ISO string (`YYYY-MM-DD`); raises `ValidationError` on invalid input |
| `Datetime` | `fields_temporal.py` | `"datetime"` | `datetime.datetime` | `TIMESTAMP` | Accepts `datetime`, `date`, or ISO string (normalizes trailing `"Z"` to `"+00:00"`) |
| `Time` | `fields_temporal.py` | `"time"` | `datetime.time` | `TIME` | Accepts `datetime.time` (and ISO strings from DB) |
| `Selection` | `fields_selection.py` | `"selection"` | `str` | `VARCHAR(max_key_len)` | `selection`: list of `(key, label)` tuples or `"key"` strings; automatically adds `InListRule` |

Common `Field.__init__` keyword arguments:
- `string: str | None = None`: UI label (defaults to `name.replace("_", " ").title()`).
- `required: bool = False`: Prepends `RequiredRule()` to `self.rules` and sets `NOT NULL` on initial `CREATE TABLE`.
- `readonly: bool = False`: Skipped on `write()` (unless `create=True` in `_prepare_values`).
- `default: Any | Callable[[Any], Any] | None = None`: Static value or 1-arg callable `default(record)` evaluated on `create()`.
- `index: bool = False`: Creates `{table}_{field}_index` in `TableManager`.
- `store: bool | None = None`: Defaults to `True` (or `False` when `compute` or `filestore` is set).
- `unique: bool = False`: Appends `UniqueRule()` to `self.rules`.
- `rules: Sequence[Rule] | None = None`: Additional validation rules (`RequiredRule`, `MaxLengthRule`, `InListRule`, `UniqueRule`).
- `compute: str | None = None`: Compute method name (forces `readonly=True`, defaults `store=False`).
- `filestore: str | None = None`: Name of the location `Char` field on the same model (forces `store=False`).

### HTML Sanitization (`sanitize_html`)

`alycante/tools/html_sanitize.py` uses `bleach.clean(..., strip=True)` with an allowlist kept in sync with `frontend/src/core/fields/richText/sanitizeHtml.ts`:
- **`ALLOWED_TAGS`**: `h1`–`h6`, `p`, `br`, `hr`, `strong`, `b`, `em`, `i`, `u`, `s`, `del`, `sub`, `sup`, `ul`, `ol`, `li`, `a`, `blockquote`, `pre`, `code`, `span`, `div`, `details`, `summary`.
- **`ALLOWED_ATTRIBUTES`**:
  - `a`: `href`, `title`, `target`, `rel`, `data-wikilink`
  - `span`: `data-page-mention`, `data-wikilink`
  - `div`: `data-embedded-database-id`, `data-callout`, `contenteditable`
  - `ul`: `data-type`
  - `li`: `data-type`, `data-checked`
  - `*`: `class`
- **`ALLOWED_PROTOCOLS`**: `http`, `https`, `mailto`, `tel`.

Because `Html.convert_to_column()` invokes `sanitize_html()`, sanitization runs automatically for both SQL-backed `Html` fields and `filestore="..."` `Html` fields (`encode_filestore_payload` calls `field.convert_to_column`).

### Content-Addressed Filestore (`alycante/filestore.py` & `alycante/orm/filestore.py`)

#### Disk Layout (`FileStore`)

`get_filestore()` returns `FileStore(get_data_dir() / _db_name())`:
- Root directory: `{DATA_DIR}/{DB_NAME}` (`DATA_DIR` defaults to `{project_root}/filestore`).
- Digest: Lowercase 64-character SHA-256 hex digest of the raw bytes (`checksum(data)`).
- On-disk path: `{DATA_DIR}/{DB_NAME}/{digest[:2]}/{digest}`.
- Database location value: Relative string `{digest[:2]}/{digest}` (`store.relative_path(digest)`). Absolute paths or path traversals (`..`) are rejected by `store.resolve(location)` and `store._assert_inside_root(path)`.
- Atomic writes: `store.put(data)` writes to a temporary file `.tmp-{digest[:8]}-*` in `{digest[:2]}/`, calls `flush()` + `os.fsync()`, and atomically renames via `os.replace(tmp_name, dest)`. If `dest` already exists, `put()` returns `digest` immediately (deduplication).
- Cleanup: `store.delete(digest)` unlinks the file and removes the 2-char prefix directory if empty.

#### Shared `content_location` Pattern

Multiple logical fields on a model can target a single stored location column via `filestore="content_location"`, discriminated by a `content_type` field (`_CONTENT_TYPE_FIELD = "content_type"`). For example, in `alycante/addons/document/models/Document.py`:

```python
class Document(Model):
    _name = "document.document"

    name = fields.Char(required=True)
    content_type = fields.Selection(
        [("html", "HTML"), ("markdown", "Markdown"), ("text", "Text")],
        required=True,
    )
    content_html = fields.Html(filestore="content_location")
    content_markdown = fields.Markdown(filestore="content_location")
    content_text = fields.Text(filestore="content_location")
    content_location = fields.Char(readonly=True, index=True)
```

1. **Schema & Validation (`validate_filestore_fields`)**:
   - Setting `filestore="content_location"` forces `store=False` on `content_html`, `content_markdown`, and `content_text`, so none of them create SQL columns.
   - `validate_filestore_fields(registry)` (called during `resolve_inheritance()`) verifies that `content_location` exists on the same model, is not itself a `filestore` field, and is a stored scalar column (`store=True`).
2. **Write Path (`persist_filestore_writes` & `explicit_filestore_locations`)**:
   - `_split_values()` and `_prepare_values()` ignore both logical `filestore=` fields and location fields (`is_filestore_location_field`), preventing callers from arbitrarily overwriting `content_location` via normal `write()` calls.
   - `_pick_active_filestore_field()` selects the active logical field using `content_type` (from `vals` or existing DB row, matching `f"content_{content_type}"` or `field._type == content_type`).
   - `encode_filestore_payload()` converts, validates, and calls `convert_to_column()` (which sanitizes HTML), returning UTF-8 `bytes` or `None` if empty (`""` or `None`).
   - Non-empty bytes are written via `store.put(payload)` and mapped to `{location_name: store.relative_path(digest)}`; empty payloads set `{location_name: None}`.
   - **Binary types (`explicit_filestore_locations`)**: When `content_type` has no matching text field (e.g. `content_type="pdf"` from `document_pdf`), `create()` allows passing an explicit `content_location` if `stored_filestore_location(raw)` confirms the file already exists in the filestore.
3. **Read Hydration (`hydrate_filestore_rows`)**:
   - When any `filestore=` field is requested in `read()`, `extra_filestore_select_columns()` automatically adds `content_location` and `content_type` to the `SELECT` list.
   - `hydrate_filestore_rows()` resolves the active sibling field for each row's `content_type`, reads and UTF-8 decodes the file from disk, sets `item[active_field] = body`, and sets all inactive sibling fields (`content_html`, `content_markdown`, `content_text`) to `None`.
   - If the active field is `None` (e.g., `content_type == "pdf"`), all text sibling fields are set to `None` without attempting to UTF-8 decode the binary PDF file.
   - If the file is missing on disk, `_load_location_bytes()` logs a warning and returns `""`.
4. **Reference Counting & Garbage Collection (`release_unreferenced_locations`)**:
   - On `write()` (when a location changes) and `unlink()`, the ORM collects previous locations (`old_locations - new_locations`).
   - `remaining_location_counts(env, model, locations)` executes `SELECT "<col>" AS loc, COUNT(*) AS n FROM "<table>" WHERE "<col>" IN (...) GROUP BY "<col>"` across **all** models and location columns in `env.registry`.
   - Only locations with `count == 0` across the entire database are deleted via `store.delete(path.name)`. Identical bodies shared by multiple records remain intact until the last reference is removed.
5. **Domain Filtering (`compile_filestore_domain_leaf`)**:
   - Supports `=`, `!=`, and `in` on logical `filestore=` fields.
   - Hashes the comparison string in memory via `location_for_domain_value(field, value)` (never writes to disk) and compiles the SQL condition against the underlying location column (`content_location = %s`, `IS NULL` for `""`/`None`).
   - Operators like `ilike` or `like` raise `ValidationError`.
6. **Legacy Column Migration (`migrate_legacy_filestore_columns`)**:
   - Runs automatically at the end of `TableManager.sync_registry()`.
   - If an older database table still has physical `TEXT` columns matching logical `filestore=` field names (e.g. `content_html`), it reads rows where `content_location` is `NULL`/`''`, writes the active `content_{type}` body into the `FileStore`, updates `content_location`, and executes `ALTER TABLE ... DROP COLUMN IF EXISTS ...`.

## Invariants & Gotchas

- **Never make `content_location` writable via standard forms**: `_split_values` and `_prepare_values` deliberately strip location columns (`is_filestore_location_field`) so client payloads cannot forge paths. Only `persist_filestore_writes` or create-time `explicit_filestore_locations` (for binary `content_type`s like PDF) can set location columns.
- **Keep HTML allowlists synchronized**: Any tag or attribute added to `alycante/tools/html_sanitize.py` must also be added to `frontend/src/core/fields/richText/sanitizeHtml.ts` so server-side write sanitization and client-side render sanitization match.
- **`UniqueRule` requires a recordset context**: `UniqueRule.validate()` queries `env[model._name].search(...)` via the `record` passed to `field.validate(converted, record=...)`. In `_prepare_values()`, `record` is only passed when `recordset._ids` is non-empty, or when `create` passes the empty model recordset in `persist_filestore_writes`.

## How to Extend or Modify

- **Add a filestore-backed field to a model**:
  1. Declare the storage location column on the model: `body_location = fields.Char(readonly=True, index=True)`.
  2. Declare one or more logical fields pointing to it: `body_html = fields.Html(filestore="body_location")`.
  3. If multiple logical fields share the same location column, also define `content_type = fields.Selection([...], required=True)` and name the fields `content_<type>` (or match `field._type` to the selection key).
- **Add a new custom validation rule**:
  1. Subclass `Rule` in `alycante/orm/fields.py` and implement `validate(self, value, *, field=None, record=None) -> None`, raising `ValidationError` on failure.
  2. Pass `rules=[MyRule()]` to any field constructor.
