# Alycante

SaaS modulaire déployé instance par instance (une installation = un serveur + PostgreSQL dédié). Les modules métier s'installent à la demande sur un module base `core` qui fournit l'ORM, le menu dynamique, les droits CRUD par modèle/groupe, le registre des modules et les champs avec règles de validation.

## Statut actuel

| Composant | Emplacement | Statut |
|-----------|-------------|--------|
| ORM custom | `alycante/orm/` | OK |
| Chargeur d'addons | `alycante/modules/registry.py` | OK |
| Addons `core` + `demo` | `alycante/addons/` | OK |
| Bootstrap | `alycante.bootstrap()` | OK |
| Django + DRF | `config/`, `api/` | OK (routes dynamiques) |
| Vues React + menus | `alycante/addons/*/views/` | OK |
| Contrôleurs HTTP Python | `alycante/addons/*/controllers/` | OK |
| Frontend React | `frontend/` | OK |
| Auth / permissions | `alycante/orm/access.py` | OK |

Le serveur Django expose une API REST qui s'appuie sur **l'ORM Alycante** (pas le Django ORM) pour les données métier.

## Documentation

Documentation complète en anglais dans [`docs/DOCS.md`](docs/DOCS.md) :

| Sujet | Lien |
|-------|------|
| Index | [docs/DOCS.md](docs/DOCS.md) |
| Créer un module | [docs/modules/creating-a-module.md](docs/modules/creating-a-module.md) |
| Manifest (`__manifest__.py`) | [docs/modules/manifest.md](docs/modules/manifest.md) |
| Architecture | [docs/architecture/overview.md](docs/architecture/overview.md) |
| CLI modules | [docs/modules/cli.md](docs/modules/cli.md) |
| Configuration | [docs/operations/configuration.md](docs/operations/configuration.md) |

## Stack

| Couche | Technologie |
|--------|-------------|
| ORM / modules | Python custom (`alycante/`) |
| Backend HTTP | Django 5 + Django REST Framework |
| Frontend | React 19 + Vite + TypeScript |
| Base de données | PostgreSQL |
| Configuration | `.env` à la racine |

## Prérequis

- Python 3.12+
- PostgreSQL

## Configuration

```bash
cp .env.example .env
```

Variables requises :

| Variable | Usage |
|----------|-------|
| `DB_*` | PostgreSQL (ORM + Django) |
| `SECRET_KEY` | Django |
| `DEBUG`, `ALLOWED_HOSTS` | Django |
| `CORS_ALLOWED_ORIGINS` | Origines autorisées pour le frontend Vite (`http://localhost:5173` par défaut) |
| `ALYCANTE_ADDONS_PATH` | Répertoire principal des addons (`alycante/addons` par défaut) |
| `CUSTOM_ADDONS_PATH` | Répertoire optionnel d'addons custom (ex. `addons/` à la racine) |
| `ALYCANTE_ADDONS` | Addons à charger (vide = tous ceux trouvés sous les paths configurés) |

## Démarrage local

Le développement full-stack repose sur **deux processus** : le backend Django (API) et le frontend Vite (UI React). Vite proxifie `/api` vers Django sur le port 8000.

### 1. Environnement Python

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .   # optionnel
```

### 2. Base PostgreSQL

```bash
createdb alycante   # si nécessaire
```

### 3. Backend — serveur Django

```bash
python manage.py migrate          # tables Django internes uniquement
python manage.py runserver
```

API disponible sur **http://127.0.0.1:8000**

| Endpoint | Description |
|----------|-------------|
| `GET /api/health/` | Statut + modèles enregistrés |
| `GET /api/menus/` | Arbre de menus (avec `frontend_path` et `api_route`) |
| `GET /api/pages/` | Registre des pages déclarées par les addons |
| `GET /api/styles/` | Feuilles de style déclarées dans les manifests (`styles[]`) |
| `GET /api/demo/contacts/` | Liste des contacts |
| `POST /api/demo/contacts/` | Créer un contact `{"name": "...", "email": "..."}` |
| `GET /api/demo/contacts/<id>/` | Détail |
| `PATCH /api/demo/contacts/<id>/` | Modifier |
| `DELETE /api/demo/contacts/<id>/` | Supprimer |

Les routes CRUD et les menus sont **auto-générés** à partir des déclarations dans chaque addon (`views/*.tsx` + `views/menus.yaml`). Les contrôleurs Python personnalisés (`controllers/`) complètent ce registre pour les endpoints sur mesure (health, webhooks, etc.). Le fichier `api/urls.py` construit les URLs Django à partir du registre HTTP.

Exemple :

```bash
curl http://127.0.0.1:8000/api/health/
curl http://127.0.0.1:8000/api/menus/
curl http://127.0.0.1:8000/api/pages/
curl -X POST http://127.0.0.1:8000/api/demo/contacts/ \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "email": "a@example.com"}'
```

Les tables métier (`demo_contact`, `core_*`, …) sont créées par l'ORM Alycante au démarrage (`bootstrap()`), pas par `migrate`.

### 4. Frontend — serveur Vite

Dans un **second terminal** (le backend doit rester lancé) :

```bash
cd frontend && npm install && npm run dev
```

`npm run dev` régénère d'abord `src/generated/addonModules.ts` à partir des paths `.env`, puis démarre Vite.

Application disponible sur **http://localhost:5173** — le menu latéral charge `/api/menus/`, les routes React et les styles addon sont résolus via `/api/pages/` et `/api/styles/`.

### 5. Smoke test ORM (sans serveur)

```bash
python scripts/orm_smoke.py
```

### 6. Gestion des modules (CLI)

Voir [docs/modules/cli.md](docs/modules/cli.md) pour la référence complète (commandes, raccourcis, `--json`).

```bash
python cli/modules list
python cli/modules sync
python cli/modules install demo
python cli/modules upgrade demo
python cli/modules uninstall demo
```

Après `pip install -e .`, la commande `alycante-modules` est aussi disponible.

## Structure

```
Alycante/
├── manage.py
├── config/             # settings Django
├── api/                # pont Django → ORM (URLs dynamiques)
├── frontend/           # shell React (Vite, templates, field snippets)
│   ├── src/core/styles/   # CSS core modulaire
│   └── src/generated/     # addonModules.ts (auto-généré depuis .env)
├── alycante/
│   ├── http/           # registres routes/menus/pages/styles, binding auto CRUD
│   ├── orm/
│   ├── modules/        # chargeur d'addons
│   └── addons/
│       ├── core/
│       │   ├── models/
│       │   └── controllers/   # endpoints Python (@route)
│       └── demo/
│           ├── models/
│           ├── controllers/   # endpoints custom (vide si CRUD auto)
│           └── views/         # pages React + menus.yaml
├── scripts/
│   └── orm_smoke.py
├── cli/
│   └── modules              # CLI gestion modules (list, sync, install, …)
├── docs/                    # documentation (EN)
├── requirements.txt
└── .env
```

## Addons

Chaque addon métier vit sous un répertoire configuré (`ALYCANTE_ADDONS_PATH` ou `CUSTOM_ADDONS_PATH`) avec un `__manifest__.py` obligatoire et des dossiers optionnels :

| Dossier | Rôle |
|---------|------|
| `models/` | Modèles ORM (`_name = "slug.model"`) |
| `views/` | Pages React (`pageDefinition`) + `menus.yaml` — source des routes UI **et** API CRUD auto |
| `styles/` | CSS spécifique à l'addon (déclaré dans manifest `styles[]`) |
| `controllers/` | Endpoints HTTP **custom** (`@route`) — ne pas redéclarer le CRUD standard |
| `data/` | Données initiales YAML (install / upgrade) |

Exemple minimal : addon `demo` (`alycante/addons/demo/`).

**Documentation détaillée :**

- [Créer un module](docs/modules/creating-a-module.md) — tutoriel pas à pas
- [Manifest](docs/modules/manifest.md) — schéma `__manifest__.py`
- [Modèles](docs/orm/writing-models.md) · [Pages React](docs/pages-and-views/page-definition.md) · [Menus](docs/pages-and-views/menus.md) · [Contrôleurs](docs/http-api/controllers.md) · [Données seed](docs/modules/seed-data.md)
- [Cycle de vie des modules](docs/modules/lifecycle.md) — install, upgrade, uninstall

## Utilisation programmatique (ORM)

```python
from alycante import bootstrap

env = bootstrap(addons=["core", "demo"])
contact = env["demo.contact"].create({"name": "Alice", "email": "a@x.com"})
print(contact.read(["name", "email"]))
```
