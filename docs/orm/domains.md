# Search Domains & Ordering

## Purpose & Scope

This document describes how `Recordset.search()` filter expressions (domains) and `order` clauses are parsed, validated, and compiled into parameterized SQL queries in `alycante/orm/domains.py`.

## Key Files & Symbols

- `alycante/orm/domains.py`
  - `DOMAIN_OPERATORS`: `{"=": "=", "!=": "!=", ">": ">", "<": "<", ">=": ">=", "<=": "<=", "in": "IN", "like": "LIKE", "ilike": "ILIKE"}`.
  - `ORDER_DIRECTIONS`: `frozenset({"ASC", "DESC"})`.
  - `_CHILD_ALIAS = "__main"`: Table alias always bound to the searched model's primary table.
  - `DomainModel`: `Protocol` requiring `_name`, `_table`, and `_fields`.
  - `DomainQuery(where_sql, params, from_sql, id_column)`: Dataclass returned by `build_domain_query()`. Exposes `add_joins(joins)` for appending delegation `JOIN` clauses required by `ORDER BY`.
  - `build_domain_query(domain: Sequence[Any], model: DomainModel) -> DomainQuery`: Main compiler producing `FROM`/`JOIN`, `WHERE`, and parameters for `SELECT __main.id FROM ... WHERE ...`.
  - `parse_domain(domain: Sequence[Any], model: DomainModel) -> tuple[str, list[Any]]`: Convenience wrapper returning `(query.where_sql, query.params)`.
  - `parse_order(order: str, model: DomainModel, *, domain_query: DomainQuery | None = None) -> str`: Validates and compiles comma-separated sort specifications into SQL `ORDER BY` fragments.
- `alycante/orm/filestore.py`
  - `compile_filestore_domain_leaf(field, field_name, operator, value, column_sql)`: Compiles `=`, `!=`, and `in` conditions on `filestore="..."` fields against the underlying location column.

## Architecture & Data Flow

### Domain Syntax & Prefix Polish Notation

A domain is a `Sequence` of leaf tuples `(field_name, operator, value)` and optional prefix boolean combinators (`"&"`, `"|"`, `"!"`):

1. **Empty domain `[]`**: Compiles to `where_sql = "TRUE"`, `params = []`.
2. **Implicit conjunction (no `"&"`, `"|"`, `"!"` tokens present)**:
   All leaf terms are joined with `AND`:
   ```python
   [("is_active", "=", True), ("name", "ilike", "%alice%")]
   # (__main."is_active" = %s AND __main."name" ILIKE %s)
   ```
3. **Explicit prefix Polish notation (when any `"&"`, `"|"`, or `"!"` token is present)**:
   `_parse_domain_expression()` evaluates the token sequence **right-to-left** using a stack:
   - Leaf tuple `(field, op, val)` -> pushes `(clause, params)` onto stack.
   - `"!"` (unary `NOT`) -> pops 1 operand, pushes `("NOT (<clause>)", params)`.
   - `"&"` (binary `AND`) -> pops 2 operands (`right`, then `left`), pushes `("(<left>) AND (<right>)", left_params + right_params)`.
   - `"|"` (binary `OR`) -> pops 2 operands (`right`, then `left`), pushes `("(<left>) OR (<right>)", left_params + right_params)`.
   - After processing all tokens, `len(stack)` must be `1` or `ValidationError` is raised.

   Example (`record_access_domain` in `alycante/orm/access.py`):
   ```python
   [
       "|",
       "|",
       "&",
       ("user_id", "=", None),
       ("group_id", "=", None),
       ("user_id", "=", env.uid),
       ("group_id", "in", group_ids),
   ]
   # (((__main."user_id" IS NULL) AND (__main."group_id" IS NULL))
   #  OR (__main."user_id" = %s))
   # OR (__main."group_id" IN (...))
   ```
   To combine two arbitrary domains safely, use `and_domains(left, right)` from `alycante/orm/access.py`, which normalizes implicit-AND lists into prefix form before prepending `"&"`.

### Operators & Special Value Handling (`_compile_domain_leaf`)

| Operator | Value | Compiled SQL | Notes |
|----------|-------|--------------|-------|
| `"="` | `None` | `<col> IS NULL` | Parameterless |
| `"!="` | `None` | `<col> IS NOT NULL` | Parameterless |
| `"="`, `"!="`, `">"`, `"<"`, `">="`, `"<="`, `"like"`, `"ilike"` | Non-null scalar | `<col> <SQL_OP> %s` | Value converted via `field.convert_to_column(value)` |
| `"in"` | Empty `list`/`tuple`/`set` | `FALSE` | Parameterless short-circuit |
| `"in"` | Non-empty sequence | `<col> IN (%s, ...)` | Each element converted via `field.convert_to_column(item)`; non-sequence raises `ValidationError` |

### Delegated Field `JOIN` Generation

When a leaf or `order` clause references a field with `field.inherited == True` (from `_inherits` delegation):
1. `_field_sql_column()` reads `parent_name = field.inherited_from` and `fk_field = field.delegate_via`.
2. `_ensure_parent_join()` resolves the parent model class, derives alias `__del_<parent_name_with_underscores>`, and appends:
   ```sql
   JOIN "<parent_table>" AS __del_demo_contact ON __main."contact_id" = __del_demo_contact.id
   ```
   to `joins` (deduplicated via `join_aliases[parent_name]`).
3. The column reference is emitted as `__del_demo_contact."<field_name>"`.

### Filestore Field Domains (`compile_filestore_domain_leaf`)

When a domain leaf targets a field with `filestore="<loc_col>"`:
1. `_compile_domain_leaf()` resolves the SQL column for `<loc_col>` (e.g. `__main."content_location"`).
2. Delegates to `compile_filestore_domain_leaf(field, field_name, operator, value, column)`:
   - Allowed operators: `"="`, `"!="`, `"in"`. Any other operator (such as `"ilike"` or `"like"`) raises `ValidationError`.
   - The comparison value is sanitized and UTF-8 hashed in memory via `location_for_domain_value(field, value)` (no file is written to disk).
   - Empty strings `""` or `None` map to `location = None` (`__main."content_location" IS NULL` for `"="`, `IS NOT NULL` for `"!="`).
   - Non-empty strings map to `"ab/<sha256>"` and compare against `__main."content_location"`.

### Order Clause Parsing (`parse_order`)

`parse_order(order, model, *, domain_query=None)` splits `order` on `","`:
- Each chunk has form `<field_name>` (defaults to `ASC`) or `<field_name> <ASC|DESC>` (case-insensitive).
- Unknown fields or directions other than `ASC`/`DESC` raise `ValidationError`.
- If a field is a `filestore=` field, ordering uses its location column.
- If a field is a delegated (`inherited=True`) field and `domain_query` is passed (as in `commands.search`), `domain_query.add_joins(extra_joins)` appends the necessary `JOIN` to `domain_query.from_sql`.

## Invariants & Gotchas

- **Mixed combinator and implicit-AND domains**: If a domain contains **any** `"&"`, `"|"`, or `"!"` string, the **entire** domain must be a valid prefix Polish expression (`len(stack) == 1` at completion). For example, `["|", ("a", "=", 1), ("b", "=", 2), ("c", "=", 3)]` has 3 leaves and only 1 binary operator, leaving 2 items on the stack and raising `ValidationError("Invalid domain expression.")`. Prefix it with `"&"` or use `and_domains()`.
- **Non-stored computed fields cannot be used in domains or `order`**: Non-stored computed fields (`compute="..."`, `store=False`) have no SQL column. Referencing them in `search()` generates SQL referencing a non-existent column (`__main."<field>"`), which fails in PostgreSQL. Only `store=True` computed fields can be searched or ordered in SQL.
- **HTTP list search filter allowlist**: While programmatic `Recordset.search()` allows any stored model field in a domain, HTTP `GET /api/<model>/?domain=...` in `ModelListCreateView._domain_from_param()` (`alycante/http/views.py`) restricts domain fields to those declared in the page's `search_filters` and only allows `"&"` and `"|"` combinators (not `"!"`).

## How to Extend or Modify

- **Combine a base filter with a dynamic filter in Python**:
  ```python
  from alycante.orm.access import and_domains

  domain = and_domains(
      [("project_id", "=", project_id)],
      ["|", ("name", "ilike", "%bug%"), ("description", "ilike", "%bug%")],
  )
  tasks = env["project.task"].search(domain, order="id desc", limit=50)
  ```
- **Add a new domain operator**:
  1. Add the operator mapping to `DOMAIN_OPERATORS` in `alycante/orm/domains.py`.
  2. Handle any special parameter formatting in `_compile_domain_leaf()` in `alycante/orm/domains.py` (and in `compile_filestore_domain_leaf()` in `alycante/orm/filestore.py` if applicable).
  3. Update `frontend/src/core/domain/matchesDomain.ts` and `frontend/src/core/search/domain.ts` if the operator is also evaluated client-side.
