# Creating a module

This tutorial walks through creating a new Alycante addon from scratch. We build a minimal **Contacts** module (`myapp`) modeled after the built-in [`demo`](../../alycante/addons/demo/) addon.

## Prerequisites

- Alycante running locally ([README setup](../README.md))
- PostgreSQL configured in `.env`
- Familiarity with Python and basic React/TypeScript

## Step 1 — Create the addon directory

Addons live under `ALYCANTE_ADDONS_PATH` (default: `alycante/addons/`) or optionally `CUSTOM_ADDONS_PATH` (default in `.env.example`: `addons/`). The **slug** is the folder name.

```bash
mkdir -p alycante/addons/myapp/{models,views,styles,data}
touch alycante/addons/myapp/__init__.py
```

Resulting layout:

```
alycante/addons/myapp/
├── __init__.py
├── __manifest__.py      # step 2
├── models/              # step 3
├── views/               # steps 4–5
├── styles/              # optional — step 2 (manifest styles[])
└── data/                # step 6 (optional)
```

## Step 2 — Write the manifest

Create `alycante/addons/myapp/__manifest__.py`:

```python
manifest = {
    "name": "My App",
    "version": "1.0.0",
    "depends": ["core"],
    "pages": [
        "views/ContactList.tsx",
        "views/ContactDetail.tsx",
    ],
    "menus": "views/menus.yaml",
    "data": ["data/contacts.yaml"],
}
```

See [Manifest reference](manifest.md) for all supported keys.

Register the module in the database catalog (does not install yet):

```bash
python cli/modules sync
python cli/modules -l
```

You should see `myapp` with state `uninstalled`.

## Step 3 — Define an ORM model

Create `alycante/addons/myapp/models/Contact.py`:

```python
from alycante.orm import Model, fields


class Contact(Model):
    _name = "myapp.contact"
    _description = "Contact"

    name = fields.Char(required=True)
    email = fields.Char()
```

**Naming rules:**

- `_name` must be `{slug}.{model}` → `myapp.contact`
- PostgreSQL table name is derived automatically → `myapp_contact`

If you have multiple models, either:

- Put them all in `models/__init__.py`, **or**
- Omit `models/__init__.py` and use one file per model (each `*.py` is imported individually)

See [Models guide](guides/models.md) for field types and loading rules.

### Extend another addon's model (optional)

To add fields or logic to a model owned by a dependency (e.g. `demo.contact`) without subclassing it in Python, declare an **extension** model in `models/`:

```python
# alycante/addons/myapp/models/ContactExtension.py
from alycante.orm import Model, fields


class ContactExtension(Model):
    _inherit = "demo.contact"
    _sequence = 20

    crm_score = fields.Integer()
```

Add the dependency and import the extension in `models/__init__.py`:

```python
# __manifest__.py
"depends": ["core", "demo"],

# models/__init__.py
from .ContactExtension import ContactExtension
```

After install, `env["demo.contact"]` includes `crm_score`. New columns are added to the `demo_contact` table on upgrade (`sync_registry`). Use `_sequence` when multiple addons extend the same model — lower values merge first.

For a new table that inherits parent fields, use [classical inheritance](guides/models.md#classical-inheritance). For composition via foreign key (e.g. employee → contact), use [delegation](guides/models.md#delegation-inheritance-_inherits).

## Step 4 — Add React pages

### List page

Create `alycante/addons/myapp/views/ContactList.tsx`:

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
  search: { name: 'ilike' },
} as const

export default function ContactList({ page }: AddonPageProps) {
  return <ModelListPage page={page} />
}
```

### Detail page

Create `alycante/addons/myapp/views/ContactDetail.tsx`:

```tsx
import { ModelDetailPage } from '@/core/ModelDetailPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'myapp.contact.detail',
  name: 'Contact',
  type: 'detail',
  model: 'myapp.contact',
  path: '/myapp/contacts/:id',
  fields: ['name', 'email'],
} as const

export default function ContactDetail({ page }: AddonPageProps) {
  return <ModelDetailPage page={page} />
}
```

The backend parses `pageDefinition` from TSX at startup and auto-generates:

| Page | Frontend route | API |
|------|----------------|-----|
| List | `/myapp/contacts` | `GET/POST /api/myapp/contacts/` |
| Detail | `/myapp/contacts/:id` | `GET/PATCH/DELETE /api/myapp/contacts/<id>/` |

See [Views and pages](guides/views-and-pages.md) for all `pageDefinition` fields and the view inheritance system.

### Extend an existing page (optional)

To inject UI into a page owned by another addon (or your own base page) without duplicating the route, add an **extension page** in `views/`:

```tsx
// alycante/addons/myapp/views/ContactListExtension.tsx
import type { ViewPatch } from '@/core/viewInheritance'

export const pageDefinition = {
  id: 'myapp.contact.list.banner',
  inherit: 'myapp.contact.list',
} as const

export const viewPatches = [
  {
    target: "//table[contains(@class,'model-table')]",
    position: 'before',
    component: 'Banner',
  },
] as const satisfies readonly ViewPatch[]

export function Banner() {
  return <p className="page-status">Hello from an extension.</p>
}
```

Register it in the manifest alongside base pages:

```python
"pages": [
    "views/ContactList.tsx",
    "views/ContactListExtension.tsx",
    "views/ContactDetail.tsx",
],
```

Extension files do not need a menu entry. See [Views and pages — Extending a page](guides/views-and-pages.md#extending-a-page) for xpath `target` selectors and patch positions.

To add a tab to the core **Parameters** screen (`/core/parameters`), inherit `core.parameters` and follow [Extending the Parameters page](guides/views-and-pages.md#extending-the-parameters-page).

## Step 5 — Declare menus

Create `alycante/addons/myapp/views/menus.yaml`:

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

The `page` value must match a `pageDefinition.id` from your TSX files.

See [Menus guide](guides/menus.md).

## Step 6 — Add seed data (optional)

Create `alycante/addons/myapp/data/contacts.yaml`:

```yaml
- model: myapp.contact
  noupdate: true
  records:
    - name: Alice
      email: alice@example.com
    - name: Bob
      email: bob@example.com
```

See [Seed data guide](guides/seed-data.md).

## Step 7 — Install the module

```bash
python cli/modules -i myapp
```

This will:

1. Verify `core` is installed (dependency)
2. Load Python models and (when Django runs) controllers
3. Create the `myapp_contact` table
4. Insert seed records
5. Rebind HTTP routes and menus

Alternatively, use the **Modules** UI at `/core/modules` or `POST /api/modules/myapp/install/`.

## Step 8 — Run and verify

**Terminal 1 — Django:**

```bash
python manage.py runserver
```

**Terminal 2 — Vite:**

```bash
cd frontend && npm run dev
```

Open **http://localhost:5173**:

- Sidebar should show **My App → Contacts**
- List page loads data from `/api/myapp/contacts/`
- Click a row to open the detail page

**API checks:**

```bash
curl http://127.0.0.1:8000/api/myapp/contacts/
curl http://127.0.0.1:8000/api/menus/
curl http://127.0.0.1:8000/api/pages/
```

## Step 9 — Custom HTTP (optional)

Only add `controllers/` for endpoints that are **not** standard CRUD (webhooks, reports, health checks). CRUD is auto-generated from `pageDefinition` — do not redeclare it.

Example pattern (from `core`):

```python
# alycante/addons/myapp/controllers/stats.py
from alycante.http.routing import route
from alycante.http.views import PublicAPIView
from rest_framework.response import Response


@route("myapp/stats/", name="myapp.stats", module="myapp")
class MyAppStatsView(PublicAPIView):
    def get(self, request):
        return Response({"count": 42})
```

See [Controllers guide](guides/controllers.md).

## Troubleshooting

| Problem | Likely cause | Fix |
|---------|--------------|-----|
| Module not in catalog | Not on disk or missing manifest | Check path; run `sync` |
| `not discoverable` | Slug filtered by `ALYCANTE_ADDONS` | Add slug to env or clear filter |
| Install fails: dependency | `core` or other `depends` missing | Install dependencies first |
| Page not in sidebar | Menu `page` id mismatch | Match `pageDefinition.id` exactly |
| TSX page not loading | File not in manifest `pages` | Add path to manifest; reinstall or restart |
| API 404 after install | Django cached old URLs | Restart `runserver` (or trigger URL refresh via API install) |
| Table missing | Install did not run | Run `python cli/modules -i myapp` |

## Next steps

- [Architecture overview](architecture/overview.md) — how the stack fits together
- [Module lifecycle](architecture/module-lifecycle.md) — upgrade and uninstall
- [CLI](cli.md) — automate install/sync in scripts
