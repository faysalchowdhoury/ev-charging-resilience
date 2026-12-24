"""Inspect local source drops: presence, size, SHA-256, schema-verification state.
Never downloads. Exits 2 if a source required for the panel is absent."""

import argparse
import json
import sys

import _bootstrap  # noqa: F401
from evresilience.config import load_yaml, repo_root
from evresilience.provenance import manifest_digest, sha256_file


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="write reports/run_manifests/validate_sources.json")
    args = ap.parse_args()
    cfg = load_yaml("datasets.yaml")
    root = repo_root()
    report, missing_required = [], []
    for key, s in cfg["sources"].items():
        d = root / s["local_dir"]
        files = sorted(p for p in d.glob("*") if p.is_file() and p.name != ".gitkeep") if d.exists() else []
        row = {
            "source": key, "access": s["access"], "required_for_panel": s["required_for_panel"],
            "local_dir": s["local_dir"], "n_files": len(files),
            "schema_verified": s["schema_verified"],
            "files": [{"name": f.name, "size_bytes": f.stat().st_size, "sha256": sha256_file(f)}
                      for f in files],
            "status": "present" if files else "ABSENT",
        }
        report.append(row)
        if s["required_for_panel"] and not files:
            missing_required.append(key)
        print(f"{key:14s} {row['status']:8s} files={len(files):3d} "
              f"schema_verified={s['schema_verified']} access={s['access']}")
    out = {"sources": report, "missing_required": missing_required}
    out["digest"] = manifest_digest(out)
    if args.write:
        p = root / "reports" / "run_manifests" / "validate_sources.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=2, sort_keys=True), encoding="utf-8")
    if missing_required:
        print(f"ERROR: required source(s) absent: {missing_required}. Place the real files under "
              f"data/raw/<source>/ (see README). No data was fetched.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
