# Configuration

Alycante reads configuration from a `.env` file at the project root. Copy `.env.example` to `.env` and adjust values for your environment.

```bash
cp .env.example .env
```

The file is loaded by:

- `config/settings.py` (Django)
- `alycante/sql_db.py` (ORM connections)
- `alycante/modules/registry.py` (addon path)
- `alycante/filestore.py` (filestore root)
- CLI via `alycante/cli/_env.py` (through bootstrap)

## PostgreSQL

| Variable | Required | Default | Read by | Purpose |
|----------|----------|---------|---------|---------|
| `DB_HOST` | No | `localhost` | `sql_db.py`, Django | PostgreSQL host |
| `DB_PORT` | No | `5432` | `sql_db.py`, Django | PostgreSQL port |
| `DB_NAME` | **Yes** | `alycante` | `sql_db.py`, Django | Database name |
| `DB_USER` | **Yes** | `alycante` | `sql_db.py`, Django | Database user |
| `DB_PASSWORD` | No | empty | `sql_db.py`, Django | Database password |

Both Django and the Alycante ORM use the same credentials. Create the database before first run:

```bash
createdb alycante
```

Missing `DB_NAME` or `DB_USER` raises `AlycanteError` at connection time.

## Data directory

| Variable | Required | Default | Read by | Purpose |
|----------|----------|---------|---------|---------|
| `DATA_DIR` | No | `{project}/filestore` | `filestore.py` | Root for on-disk instance data (filestore) |

Relative paths are resolved from the project root. The directory is created on demand and is gitignored (`/filestore/`).

Content-addressed files are stored at:

```
{DATA_DIR}/{DB_NAME}/{checksum[:2]}/{checksum}
```

`DB_NAME` isolates filestore files per database. Database rows keep only the relative location `{checksum[:2]}/{checksum}`, never an absolute path.

`document.document` stores its body this way (`filestore="content_location"`). Html/Markdown fields without that option stay PostgreSQL `TEXT` (slash commands, bios, …). See [Models — Filestore fields](guides/models.md#filestore-fields-filestore).

## Django

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `SECRET_KEY` | No | insecure dev key | Django signing and sessions |
| `DEBUG` | No | `True` | Django debug mode (`true`/`1`/`yes`/`on`) |
| `ALLOWED_HOSTS` | No | `localhost,127.0.0.1` | Comma-separated host header allowlist |

Set a strong `SECRET_KEY` in production.

## CORS

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `CORS_ALLOWED_ORIGINS` | No | `http://localhost:5173,http://127.0.0.1:5173` | Origins allowed to call the API from the browser |

Required for local development with Vite on port 5173 proxying or calling Django on port 8000.

## Alycante addons

| Variable | Required | Default | Read by | Purpose |
|----------|----------|---------|---------|---------|
| `ALYCANTE_ADDONS_PATH` | No | `alycante/addons` | `registry.py`, Django settings, Vite | Primary directory containing addon folders |
| `CUSTOM_ADDONS_PATH` | No | empty | `registry.py`, Django settings, Vite | Optional second addon tree (scanned after primary) |
| `ALYCANTE_ADDONS` | No | empty (all) | `registry.py`, Django settings | Comma-separated slug filter — only these addons are discoverable |
| `ALYCANTE_INIT_DB` | No | `True` | `api/alycante.py`, CLI | Run `sync_registry` during bootstrap (create/alter tables) |

### `ALYCANTE_ADDONS_PATH`

Relative paths are resolved from the project root. Must be an existing directory.

Example — external addons directory:

```
ALYCANTE_ADDONS_PATH=/opt/alycante/addons
```

### `CUSTOM_ADDONS_PATH`

Optional second addon root for instance-specific modules (default in `.env.example`: `addons/` at the project root). When set and the directory exists, addons are discovered there **after** the primary path. If the same slug exists in both trees, the primary path wins.

The frontend reads both paths when generating `frontend/src/generated/addonModules.ts` (`npm run generate:addons`). Regenerate after changing either variable.

Example:

```
CUSTOM_ADDONS_PATH=addons
# or absolute:
CUSTOM_ADDONS_PATH=/opt/mycompany/alycante-addons
```

### `ALYCANTE_ADDONS`

When empty, every subdirectory with `__manifest__.py` under **either** configured addons path is discoverable.

When set, restricts which slugs appear in the catalog and can be installed:

```
ALYCANTE_ADDONS=core,demo,myapp
```

Addons on disk but not in this list show as **not discoverable** in the module catalog.

### `ALYCANTE_INIT_DB`

| Value | Effect |
|-------|--------|
| `True` (default) | Bootstrap runs `sync_registry` — creates missing tables and columns |
| `False` | Skip schema sync on bootstrap — useful if an external process manages schema |

Install and upgrade always run their own schema operations regardless of this flag.

## Planned / unused

| Variable | Status |
|----------|--------|
| `REDIS_URL` | Listed in `.env.example` for future Celery integration — not wired yet |

## Example `.env`

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=alycante
DB_USER=alycante
DB_PASSWORD=secret

DATA_DIR=filestore

SECRET_KEY=change-me-to-a-random-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

ALYCANTE_ADDONS_PATH=alycante/addons
CUSTOM_ADDONS_PATH=addons
ALYCANTE_ADDONS=
ALYCANTE_INIT_DB=True
```

## Related

- [Architecture overview](architecture/overview.md)
- [Module lifecycle](architecture/module-lifecycle.md)
- [CLI](cli.md)
- [Project README](../README.md#configuration)
