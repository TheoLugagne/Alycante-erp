#!/usr/bin/env python3
"""Interactive Alycante ORM shell."""

from __future__ import annotations

import code
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from alycante import bootstrap

env = bootstrap()

model_names = sorted(name for name, _ in env.registry.items())
banner = f"""
Alycante ORM shell — {len(model_names)} model(s) loaded.

  env                 bootstrapped Environment
  bootstrap           re-run bootstrap(addons=[...])
  models              list of registered model names

Examples:
  env["demo.contact"].search([])
  env["core.user"].search([], limit=5)

Ctrl-D or exit() to quit.
""".strip()

namespace = {
    "env": env,
    "bootstrap": bootstrap,
    "ROOT": ROOT,
    "models": model_names,
}

code.interact(banner=banner, local=namespace)
