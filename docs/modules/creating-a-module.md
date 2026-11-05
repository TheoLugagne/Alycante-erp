# Creating a Module (End-to-End Guide)

## Purpose & Scope

This guide walks through creating, extending, installing, and verifying an Alycante addon from scratch. It covers the complete file structure under `alycante/addons/<slug>/` (or `CUSTOM_ADDONS_PATH`), manifest declaration, ORM model creation and `_inherit` extension, React TSX list/form/extension pages, `menus.yaml`, YAML seed data, custom HTTP controllers, and CLI verification.

## Key Files & Symbols

- `alycante/modules/registry.py` — `get_addons_roots()`, `discover_addons()`, `load_addon()`, `_import_model_modules()`, `_import_controller_modules()`: Discovers addon directories and loads `models/` and `controllers/`.
- `alycante/modules/installation.py` — `sync_available_modules()`, `install_module()`, `upgrade_module()`, `uninstall_module()`.
- `alycante/addons/demo/` — Reference minimal addon (`__manifest__.py`, `models/__init__.py`, `views/ContactList.tsx`, `views/ContactListExtension.tsx`, `views/ContactForm.tsx`, `views/menus.yaml`, `data/contacts.yaml`).

## Architecture & Data Flow

An addon's components connect across backend and frontend through four declarative contracts:

1. **Filesystem Slug**: The addon's directory name under `ALYCANTE_ADDONS_PATH` (default `alycante/addons/`) or `CUSTOM_ADDONS_PATH` (e.g. `addons/`) is its **slug** (e.g. `myapp`).
2. **ORM Model Prefix**: Every primary model defined by the addon must have `_name = "<slug>.<model>"` (e.g. `"myapp.contact"`), which maps to PostgreSQL table `myapp_contact`.
3. **Manifest Registration (`__manifest__.py`)**: Declares metadata (`name`, `version`, `depends`) and asset paths (`pages`, `menus`, `styles`, `data`).
4. **View & Menu Binding**: At startup or install/upgrade, the backend parses `pageDefinition` from each TSX file in `pages[]`, generates DRF CRUD endpoints (`/api/<slug>/<plural_model>/`), binds `menus.yaml` entries, and syncs metadata into `core.model`, `core.field`, `core.page`, `core.page.list.column`, and `core.menu.entry`.

## How to Extend or Modify

### Step 1 — Create the Addon Directory Layout

```bash
mkdir -p alycante/addons/myapp/{models,views,styles,data,controllers}
touch alycante/addons/myapp/__init__.py
```

```
alycante/addons/myapp/
├── __init__.py
├── __manifest__.py
├── models/
│   └── __init__.py
├── views/
│   ├── ContactList.tsx
│   ├── ContactForm.tsx
│   ├── ContactListExtension.tsx   # optional view extension
│   └── menus.yaml
├── styles/                        # optional CSS files
├── data/
│   └── contacts.yaml              # optional seed records
└── controllers/                   # optional non-CRUD endpoints
```

### Step 2 — Author `__manifest__.py`

Create `alycante/addons/myapp/__manifest__.py`:

```python
manifest = {
    "name": "My App",
    "version": "1.0.0",
    "depends": ["core"],
    "pages": [
        "views/ContactList.tsx",
        "views/ContactListExtension.tsx",
        "views/ContactForm.tsx",
    ],
    "menus": "views/menus.yaml",
    "styles": [],
    "data": ["data/contacts.yaml"],
}
```

Sync the catalog so `core.module` registers `myapp`:

```bash
python cli/modules sync
python cli/modules -l
```

### Step 3 — Define ORM Models (`models/`)

 `_iter_addon_module_files(addon_name, "models")` in `alycante/modules/registry.py` follows a strict rule:
- If `models/__init__.py` exists, **only** `models/__init__.py` is imported (you must import or define all model classes inside `models/__init__.py`).
- If `models/__init__.py` does **not** exist, every non-underscore `models/*.py` file is imported in alphabetical order.

Create `alycante/addons/myapp/models/__init__.py`:

```python
from alycante.orm import Model, fields


class Contact(Model):
    _name = "myapp.contact"
    _description = "Contact"

    name = fields.Char(required=True, string="Name")
    email = fields.Char(string="Email")
```

#### Extending Another Addon's Model (`_inherit`)
To add fields or override methods on an existing model from a dependency in `depends` (e.g. `"demo"`):

```python
from alycante.orm import Model, fields


class DemoContactExtension(Model):
    _inherit = "demo.contact"
    _sequence = 20

    crm_score = fields.Integer(string="CRM Score", default=0)
```

During `load_addon()`, extension models (`classify_model(cls) is InheritanceMode.extension`, where `_inherit` is set without a different `_name`) are collected and merged onto the target model in `target_registry.resolve_inheritance()` ordered by `_sequence`.

### Step 4 — Create React TSX Pages (`views/*.tsx`)

#### Base List Page (`views/ContactList.tsx`)
```tsx
import { ModelListPage } from '@/core/ModelListPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'myapp.contact.list',
  name: 'Contacts',
  type: 'list',
  model: 'myapp.contact',
  path: '/myapp/contacts',
  fields: ['name', 'email'],
  search: { name: 'ilike', email: 'ilike' },
} as const

export default function ContactList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
```

#### Base Form / Detail Page (`views/ContactForm.tsx`)
```tsx
import { ModelDetailPage } from '@/core/ModelDetailPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'myapp.contact.form',
  name: 'Contact',
  type: 'form',
  model: 'myapp.contact',
  path: '/myapp/contacts/:id',
  fields: [
    { name: 'name', pos: 'left' },
    { name: 'email', pos: 'right' },
  ],
} as const

export default function ContactForm({ page }: AddonPageProps) {
  return <ModelDetailPage page={page} />
}
```

#### Extension Page (`views/ContactListExtension.tsx`)
```tsx
import type { ViewPatch } from '@/core/viewInheritance'

export const pageDefinition = {
  id: 'myapp.contact.list.banner',
  inherit: 'myapp.contact.list',
  sequence: 10,
} as const

export const viewPatches = [
  {
    target: "//table[contains(@class,'model-table')]",
    position: 'before',
    component: 'Banner',
  },
] as const satisfies readonly ViewPatch[]

export function Banner() {
  return <p className="page-status">Custom extension banner</p>
}
```

### Step 5 — Declare Sidebar Menus (`views/menus.yaml`)

```yaml
menus:
  - id: myapp.menu
    name: My App
    sequence: 20

  - id: myapp.contacts
    name: Contacts
    parent_id: myapp.menu
    page: myapp.contact.list
    sequence: 10
```

### Step 6 — Add YAML Seed Data (`data/contacts.yaml`)

```yaml
- model: myapp.contact
  noupdate: true
  records:
    - id: contact_alice
      name: Alice
      email: alice@example.com
    - id: contact_bob
      name: Bob
      email: bob@example.com
```

### Step 7 — Optional Custom Controller (`controllers/stats.py`)

Only add a controller for non-CRUD endpoints (list/detail/unlink CRUD is already bound from `ContactList.tsx` and `ContactForm.tsx`):

```python
from rest_framework.response import Response
from alycante.http.env import get_env
from alycante.http.routing import route
from alycante.http.views import AuthenticatedAPIView, orm_error_response
from alycante.exceptions import AlycanteError


@route("myapp/stats/", name="myapp.stats", module="myapp", methods=("GET",))
class MyAppStatsView(AuthenticatedAPIView):
    def get(self, request):
        env = get_env()
        try:
            records = env["myapp.contact"].search([])
            return Response({"count": len(records)})
        except AlycanteError as exc:
            return orm_error_response(exc)
```

### Step 8 — Install, Upgrade & Verify

```bash
# Install the module (creates tables, loads seed data, syncs metadata)
python cli/modules -i myapp

# After subsequent model, view, or data edits, upgrade the module:
python cli/modules -u myapp
```

If you added a new addon root directory (e.g. enabling `CUSTOM_ADDONS_PATH`), regenerate the frontend Vite glob map:

```bash
cd frontend && npm run generate:addons
```

## Invariants & Gotchas

- **`models/__init__.py` shadowing**: If `models/__init__.py` exists, `alycante/modules/registry.py` only imports `models/__init__.py` and ignores sibling `models/*.py` files unless `models/__init__.py` explicitly imports them.
- **Controller double-import hazard**: Conversely, `controllers/` imports **all** non-underscore `*.py` files (`all_modules=True`). Never import controller classes inside `controllers/__init__.py` or `@route` will register the same route name twice and raise `AlycanteError`.
- **Model prefix must match addon slug**: `uninstall_module()` drops tables and unregisters models matching `{slug}.*` (`env.registry.unregister_prefix(f"{slug}.")`), and `metadata_sync.py` groups models by `model_name.partition(".")[0]`. Always name models `<slug>.<model>`.
- **Default ACL**: Newly created models require `core.model.access` rules (seeded in `data/*.yaml` or configured in Groups UI) before non-superuser accounts can read/write them.

## See Also

- [`./manifest.md`](./manifest.md)
- [`./lifecycle.md`](./lifecycle.md)
- [`./seed-data.md`](./seed-data.md)
- [`./cli.md`](./cli.md)
- [`../pages-and-views/page-definition.md`](../pages-and-views/page-definition.md)
- [`../http-api/controllers.md`](../http-api/controllers.md)
