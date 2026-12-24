from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").exists():
            return parent
    return Path.cwd()


def load_yaml(name: str) -> dict[str, Any]:
    with open(repo_root() / "configs" / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def fail(msg: str, code: int = 2) -> None:
    """Clear failure for a missing required input."""
    print(f"ERROR: {msg}", file=sys.stderr)
    raise SystemExit(code)
