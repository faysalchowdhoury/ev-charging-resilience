"""Write per-file provenance manifests for local raw drops. This script does NOT download anything;
retrieval details (release, retrieval time) must be supplied by the person who obtained the file."""

import argparse

import _bootstrap  # noqa: F401
from evresilience.config import fail, load_yaml, repo_root
from evresilience.ingestion import LOADERS
from evresilience.provenance import write_manifest


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, choices=sorted(LOADERS))
    ap.add_argument("--release", required=True, help="source release/version as stated by the provider")
    ap.add_argument("--retrieved-at", required=True, help="ISO-8601 time the file was obtained")
    args = ap.parse_args()
    cfg = load_yaml("datasets.yaml")["sources"][args.source]
    d = repo_root() / cfg["local_dir"]
    files = sorted(p for p in d.glob("*") if p.is_file() and p.name != ".gitkeep") if d.exists() else []
    if not files:
        fail(f"no files in {cfg['local_dir']}; nothing to describe")
    loader = LOADERS[args.source](source_release=args.release, retrieved_at=args.retrieved_at)
    for f in files:
        m = loader.manifest(f)
        out = repo_root() / "reports" / "run_manifests" / f"manifest_{args.source}_{f.name}.json"
        write_manifest(m, out)
        print(f"wrote {out.relative_to(repo_root())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
