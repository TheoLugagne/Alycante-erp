# Reference Addon (`demo`) — Models, Inheritance & Views

## Purpose & Scope

`alycante/addons/demo/` is the canonical reference addon demonstrating how to build a complete Alycante module on top of `core`. It illustrates base ORM models (`demo.contact`), in-place model extension (`_inherit = "demo.contact"`), delegation inheritance (`_inherits = {"demo.contact": "contact_id"}` on `demo.employee`), generic CRUD TSX views, XPath view patching (`viewPatches`), YAML menus, seed records, RBAC permissions, and per-addon `.po` translations.

## Key Files & Symbols

- `alycante/addons/demo/__manifest__.py` — `manifest`: Declares `name: "Demo"`, `version: "1.1.0"`, `depends: ["core"]`, `pages` (`ContactList.tsx`, `ContactListExtension.tsx`, `ContactForm.tsx`, `ContactEditForm.tsx`, `ContactCreate.tsx`), `menus: "views/menus.yaml"`, and `data` (`data/contacts.yaml`, `data/permissions.yaml`).
- `alycante/addons/demo/models/Contact.py` — `Contact` (`_name = "demo.contact"`): Base model with `name = fields.Char(required=True)` and `email = fields.Char()`.
- `alycante/addons/demo/models/ContactExtension.py` — `ContactExtension` (`_inherit = "demo.contact"`, `_sequence = 10`): Extends `demo.contact` in place with `phone = fields.Char()`, `notes = fields.Text()`, `bio_html = fields.Html(string="Bio (HTML)")`, `bio_md = fields.Markdown(string="Bio (Markdown)")`, and classmethod `_on_write(cls, recordset, vals)` that strips whitespace from `vals["phone"]`.
- `alycante/addons/demo/models/Employee.py` — `Employee` (`_name = "demo.employee"`, `_inherits = {"demo.contact": "contact_id"}`): Delegation inheritance model with `contact_id = fields.Many2One("demo.contact", required=True, ondelete="cascade")` and `department = fields.Char()`.
- `alycante/addons/demo/views/ContactList.tsx` — `ContactList` (`id: 'demo.contact.list'`, `path: '/demo/contacts'`, `type: 'list'`, `fields: ['name', 'email']`, `search: { name: 'ilike' }`): Delegates to `<ModelListPage page={page} />`.
- `alycante/addons/demo/views/ContactListExtension.tsx` — `Banner`, `pageDefinition` (`id: 'demo.contact.list.banner'`, `inherit: 'demo.contact.list'`), `viewPatches`: Injects `<Banner />` `before` `//table[contains(@class,'model-table')]`.
- `alycante/addons/demo/views/ContactForm.tsx`, `ContactEditForm.tsx`, `ContactCreate.tsx` — Form views for `demo.contact` at `/demo/contacts/:id` (`demo.contact.form`), `/demo/contacts/:id/edit` (`demo.contact.edit`), and `/demo/contacts/new` (`demo.contact.create`), rendering `['name', 'email', 'phone', 'notes', 'bio_html', 'bio_md']` via `<ModelFormPage page={page} />`.
- `alycante/addons/demo/views/menus.yaml` — Declares top-level menu `demo.menu` (`name: Demo`, `sequence: 5`) and child `demo.contacts` (`name: Contacts`, `parent_id: demo.menu`, `page: demo.contact.list`, `sequence: 10`).
- `alycante/addons/demo/data/contacts.yaml` & `data/permissions.yaml` — Seeds `demo.contact` records (`alice`, `bob`) and `core.model.access` rules for `demo.contact` and `demo.employee` (full CRUD for `Administration`, read-only for `Internal`).
- `alycante/addons/demo/i18n/fr.po` — Per-addon French translations (`Contacts`, `Contact`, `Employees` → `Employés`).

## Architecture & Data Flow

### 1. Model Inheritance Patterns (`_inherit` vs. `_inherits`)
1. **In-Place Extension (`ContactExtension` in `models/ContactExtension.py`)**:
   - Declares `_inherit = "demo.contact"` without a new `_name` and sets `_sequence = 10`.
   - When the ORM registry builds `demo.contact`, it merges `phone`, `notes`, `bio_html`, and `bio_md` directly into the `demo_contact` database table and chains `ContactExtension._on_write` with base write hooks.
   - Because the fields live on `demo.contact`, `ContactForm.tsx` can list `'phone'`, `'notes'`, `'bio_html'`, and `'bio_md'` directly in `pageDefinition.fields`.
2. **Delegation Inheritance (`Employee` in `models/Employee.py`)**:
   - Declares `_name = "demo.employee"` and `_inherits = {"demo.contact": "contact_id"}` alongside `contact_id = fields.Many2One("demo.contact", required=True, ondelete="cascade")`.
   - `demo.employee` has its own table (`demo_employee`) storing `contact_id` and `department`, while transparently exposing `demo.contact` fields (`name`, `email`, `phone`, `notes`, `bio_html`, `bio_md`) for reads and writes on `demo.employee` recordsets. Creating a `demo.employee` without an explicit `contact_id` automatically creates the backing `demo.contact` record.
   - See [`../orm/INDEX.md`](../orm/INDEX.md) for the underlying ORM inheritance mechanics.

### 2. CRUD Pages & XPath View Extension Flow
1. `ContactList.tsx` defines base page `demo.contact.list` at `/demo/contacts` and returns `<ModelListPage page={page} />`.
2. `ContactListExtension.tsx` declares `inherit: 'demo.contact.list'` (no `path` or `type` needed) and exports:
   ```ts
   export const viewPatches = [
     {
       target: "//table[contains(@class,'model-table')]",
       position: 'before',
       component: 'Banner',
     },
   ] as const satisfies readonly ViewPatch[]
   ```
3. At runtime, `discoverPages()` wraps `ContactList` with `wrapPageWithExtensions()`. When `/demo/contacts` renders, `ViewPatchPageShell` loads `ContactListExtension.tsx` via `loadPageExtensions('demo.contact.list')` and `applyPatches()` inserts `<Banner />` immediately before the `<table class="model-table">` rendered by `ModelListPage` → `ListViewTemplate`.

### 3. Seed Data & Permissions
- Both `data/contacts.yaml` and `data/permissions.yaml` specify `noupdate: true`, meaning their records (`demo.contact_alice`, `demo.contact_bob`, and the four `core.model.access` entries) are created on initial install of `demo` and preserved across module upgrades.

## Invariants & Gotchas

- **Register every TSX page and extension in `__manifest__.py`**: Both base pages (`ContactList.tsx`) and extension views (`ContactListExtension.tsx`) must be listed in `manifest["pages"]` AND exported from `views/*.tsx` so both the backend page registry and frontend `generateAddonModules.mjs` discover them.
- **Export named patch components**: In `ContactListExtension.tsx`, `viewPatches` references `component: 'Banner'`, which requires `export function Banner()` to be a named export (or `default` if `component` is omitted).
- **`demo.employee` permissions vs. UI views**: `demo.employee` is registered in `models/Employee.py` and `data/permissions.yaml` (and translated in `i18n/fr.po`), but does not ship default `EmployeeList.tsx` / `EmployeeForm.tsx` views in `__manifest__.py["pages"]` out of the box.

## How to Extend or Modify

- **Adding `EmployeeList.tsx` and `EmployeeForm.tsx` views for `demo.employee`**:
  1. Create `alycante/addons/demo/views/EmployeeList.tsx` (`id: 'demo.employee.list'`, `model: 'demo.employee'`, `path: '/demo/employees'`, `type: 'list'`, `fields: ['name', 'email', 'department']`) returning `<ModelListPage page={page} />`.
  2. Create `alycante/addons/demo/views/EmployeeForm.tsx` (`id: 'demo.employee.form'`, `model: 'demo.employee'`, `path: '/demo/employees/:id'`, `type: 'form'`, `fields: ['name', 'email', 'phone', 'department']`) returning `<ModelFormPage page={page} />`.
  3. Add `"views/EmployeeList.tsx"` and `"views/EmployeeForm.tsx"` to `pages` in `alycante/addons/demo/__manifest__.py`, add a menu item under `demo.menu` in `views/menus.yaml`, run `cd frontend && npm run generate:addons`, and upgrade the `demo` module.
