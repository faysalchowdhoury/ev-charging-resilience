"""Shared types and helpers for pipeline stage manifests."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_DIR = ROOT / "reports" / "pipeline"
EVIDENCE_CLASSES = ("reported", "modeled", "simulated", "absent")


@dataclass
class StageManifest:
    stage: str
    title: str
    evidence_class: str
    counts: dict[str, Any]
    inputs: list[dict[str, str]] = field(default_factory=list)
    checks: dict[str, bool] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.evidence_class not in EVIDENCE_CLASSES:
            raise ValueError(f"unknown evidence class {self.evidence_class!r}")

    def write(self, directory: Path = MANIFEST_DIR) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{self.stage}.json"
        path.write_text(json.dumps(asdict(self), indent=2, sort_keys=True), encoding="utf-8")
        return path


def load_manifest(stage: str, directory: Path = MANIFEST_DIR) -> dict[str, Any]:
    path = directory / f"{stage}.json"
    if not path.exists():
        raise FileNotFoundError(f"stage manifest {path} is missing; run the pipeline stages first")
    return json.loads(path.read_text(encoding="utf-8"))


def require(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"required pipeline input is absent: {path}")
    return path


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def input_record(path: Path, root: Path = ROOT) -> dict[str, str]:
    p = require(path)
    return {"path": str(p.relative_to(root)).replace("\\", "/"), "sha256": sha256_of(p)}
