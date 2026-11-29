"""Write the API's OpenAPI document where the web app generates its TypeScript types from.

Usage (from apps/api):  uv run python scripts/dump_openapi.py
"""

from __future__ import annotations

import json
from pathlib import Path

from sunke.api.app import create_app
from sunke.config.settings import REPO_ROOT

TARGET = REPO_ROOT / "apps" / "web" / "src" / "lib" / "api" / "openapi.json"


def render() -> str:
    spec = create_app().openapi()
    return json.dumps(spec, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


if __name__ == "__main__":
    Path(TARGET).parent.mkdir(parents=True, exist_ok=True)
    Path(TARGET).write_text(render(), encoding="utf-8")
    print(f"wrote {TARGET}")
