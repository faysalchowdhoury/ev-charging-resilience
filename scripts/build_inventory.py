"""Build the station inventory (reported/potential supply). --dry-run uses synthetic fixtures only."""

import argparse

import _bootstrap  # noqa: F401
from evresilience.config import fail, load_yaml, repo_root
from evresilience.fixtures import make_stations
from evresilience.guards import write_table
from evresilience.ingestion.afdc_loader import AfdcLoader
from evresilience.ingestion.base import MissingInputError, SchemaNotVerifiedError
from evresilience.provenance import write_manifest


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    root = repo_root()
    if args.dry_run:
        df = make_stations()
        df = df.assign(connector_types=df["connector_types"].apply("|".join))
        p = write_table(df, root / "data" / "dry_run" / "station_inventory.csv")
        print(f"[DRY RUN, SYNTHETIC FIXTURES] wrote {p.relative_to(root)} ({len(df)} rows)")
        return 0
    cfg = load_yaml("datasets.yaml")["sources"]["afdc_current"]
    files = sorted((root / cfg["local_dir"]).glob("*.csv")) if (root / cfg["local_dir"]).exists() else []
    if not files:
        fail(f"AFDC current file absent in {cfg['local_dir']}. Place the real download there.")
    loader = AfdcLoader(column_map=cfg["column_map"], schema_verified=cfg["schema_verified"],
                        source_release=cfg.get("release"), retrieved_at=cfg.get("retrieved_at"))
    try:
        raw = loader.read_raw(files[0])
        canon = loader.to_canonical(raw)
    except (SchemaNotVerifiedError, MissingInputError, KeyError) as e:
        fail(str(e))
    canon["snapshot_date"] = str(cfg["retrieved_at"])[:10]
    canon["connector_types"] = canon["connector_types"].apply("|".join)
    canon["updated_at"] = canon["updated_at"].astype("string")
    out = write_table(canon, root / "data" / "processed" / "station_inventory_snapshot.csv")
    m = loader.manifest(files[0], raw, time_col="Updated At")
    m["row_count_in_scope_50_states_dc"] = int(canon["in_scope_50_states_dc"].sum())
    m["territory_or_out_of_scope_rows"] = int((~canon["in_scope_50_states_dc"]).sum())
    m["verification_note"] = "Header and codes checked against the official dictionary on 2026-12-23"
    m["retrieval_endpoint"] = cfg.get("retrieval_endpoint")
    write_manifest(m, root / "reports" / "run_manifests" / "inventory_afdc_current.json")
    print(f"wrote {out.relative_to(root)} ({len(canon)} rows, "
          f"{int(canon['in_scope_50_states_dc'].sum())} in 50 states + DC); evidence_class=reported")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
