"""The committed OpenAPI document (which the web app's types are generated from) must match the
API as it is now. If this fails: `make api-types`."""

import importlib.util
from pathlib import Path

from sunke.config.settings import REPO_ROOT


def test_committed_openapi_matches_the_api() -> None:
    spec = importlib.util.spec_from_file_location(
        "dump_openapi", Path(__file__).parents[2] / "scripts" / "dump_openapi.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    committed = (REPO_ROOT / "apps/web/src/lib/api/openapi.json").read_text(encoding="utf-8")
    assert committed == module.render(), "run `make api-types` and commit the result"
