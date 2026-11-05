# Operations — Documentation Index

## Overview

This section covers configuring, installing, running, deploying, and testing an Alycante instance. Operational configuration lives in the root `.env` file (templated by `.env.example`), automation scripts live in `setup/`, backend tests run with `pytest` under `tests/`, and frontend tests run with `vitest` under `frontend/tests/`.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./configuration.md`](./configuration.md) | All `.env` environment variables (`DB_*`, `DATA_DIR`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `ALYCANTE_ADDONS_PATH`, `CUSTOM_ADDONS_PATH`, `ALYCANTE_ADDONS`, `ALYCANTE_INIT_DB`) and the exact files that read each variable. | Setting up `.env`, configuring addon directories or filestore paths, or debugging environment variable resolution across Django, ORM, CLI, and Vite. |
| [`./setup-scripts.md`](./setup-scripts.md) | Detailed reference for `setup/_common.sh`, `setup/install.sh`, `setup/deploy.sh`, `setup/run.sh`, `setup/run-cli.sh`, `setup/shell.sh`, and `setup/shell.py`. | Installing a dev environment, starting backend + frontend dev servers, running `alycante-modules` CLI commands, deploying updates, or opening an interactive ORM REPL. |
| [`./testing.md`](./testing.md) | Backend `pytest` architecture (`tests/conftest.py`, isolated `ModelRegistry` & mock cursor patterns, filestore `tmp_path` fixtures) and frontend `vitest` setup (`frontend/vite.config.ts`, `frontend/tests/setupI18n.ts`). | Running or writing backend Python tests or frontend TypeScript/React tests. |
