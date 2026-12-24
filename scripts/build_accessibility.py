"""Potential (inventory) and status-adjusted accessibility. Needs a supplied OD travel-time table."""

import argparse

import pandas as pd

import _bootstrap  # noqa: F401
from evresilience.config import fail, load_yaml, repo_root
from evresilience.fixtures import make_od, make_origins, make_stations, make_status
from evresilience.guards import write_table
from evresilience.metrics.accessibility import (
    compatible_stations,
    potential_accessibility,
    status_adjusted_accessibility,
)


def run_national(root, cfg) -> int:

    import numpy as np

    from evresilience import national as nat
    from evresilience.ingestion.afdc_loader import STATES_AND_DC
    from evresilience.provenance import build_file_manifest, write_manifest

    inv_p = root / "data" / "processed" / "station_inventory_snapshot.csv"
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    for p in (inv_p, cp, gz):
        if not p.exists():
            fail(f"{p.relative_to(root)} missing; run build_inventory.py / place Census files first.")
    P = {**cfg["potential"], **cfg["national"]}
    inv = pd.read_csv(inv_p, low_memory=False)
    origins = nat.in_scope_origins(nat.load_tract_origins(cp, gz), STATES_AND_DC)
    thr = P["thresholds_km"]
    tabs = root / "paper" / "tables"
    parts, state_tabs, notes = [], [], {"n_tracts": len(origins), "population": int(origins["population"].sum())}
    for sc in P["scenarios"]:
        st, rep = nat.eligible_stations(inv, sc)
        acc = nat.run_accessibility(origins, st, P)
        acc["scenario"] = sc
        parts.append(acc)
        bs = nat.coverage_by_state(acc, origins, thr)
        bs["scenario"] = sc
        state_tabs.append(bs)
        notes[sc] = {"stations": rep, "eligible_after_missing_ports": int(st["n_ports"].notna().sum())}
        print(f"{sc}: {len(st)} stations -> {len(acc)} tracts")
    full = pd.concat(parts, ignore_index=True)
    full["is_synthetic_fixture"] = False
    write_table(full, root / "data" / "processed" / "tract_accessibility.csv")
    by_state = pd.concat(state_tabs, ignore_index=True)
    write_table(by_state, tabs / "coverage_by_state.csv")
    # Headline: national population-weighted coverage as a DESCRIPTIVE statistic (no CI). The 50 states + DC are
    # the whole study area, not a sample, so a sampling interval is not appropriate for the headline.
    head, dist, boot = [], [], []
    for sc in P["scenarios"]:
        bs = by_state[by_state["scenario"] == sc]
        for t in thr:
            col = f"pop_within_{t:g}km"
            share_state = bs[col] / bs["population"]
            head.append({"scenario": sc, "threshold_km": t, "population": int(bs["population"].sum()),
                         "population_covered": int(bs[col].sum()), "share": bs[col].sum() / bs["population"].sum(),
                         "n_states": len(bs)})
            lo, hi = share_state.idxmin(), share_state.idxmax()
            dist.append({"scenario": sc, "threshold_km": t, "state_share_min": share_state.min(),
                         "state_share_p25": share_state.quantile(0.25), "state_share_median": share_state.median(),
                         "state_share_p75": share_state.quantile(0.75), "state_share_max": share_state.max(),
                         "lowest_state": bs.loc[lo, "state"], "highest_state": bs.loc[hi, "state"]})
            boot.append({"scenario": sc, **nat.national_share_ci(bs, t, n_boot=P["bootstrap"]["n_boot"],
                                                               seed=P["bootstrap"]["seed"])})
    write_table(pd.DataFrame(head), tabs / "national_coverage.csv")
    write_table(pd.DataFrame(dist), tabs / "state_coverage_distribution.csv")
    sb = pd.DataFrame(boot)
    sb["interpretation"] = ("supplementary only: percentile bootstrap over 51 jurisdictions under a hypothetical "
                            "state-superpopulation; states are the full study area, so this is not a sampling CI")
    write_table(sb, tabs / "supplementary_between_state_bootstrap.csv")
    write_table(nat.station_funnel(inv), tabs / "station_funnel.csv")
    dens = []
    for sc in P["scenarios"]:
        d = nat.coverage_by_density(full[full["scenario"] == sc], origins, thr)
        d["scenario"] = sc
        dens.append(d)
    write_table(pd.concat(dens, ignore_index=True), tabs / "coverage_by_density_proxy.csv")
    # sensitivity: status inclusion and geocode precision (dc_any)
    sens = []
    for label, kw in {"baseline_E_only": {}, "include_temporarily_unavailable": {"include_temporarily_unavailable": True},
                      "exclude_approximate_geocode": {"exclude_approximate_geocode": True}}.items():
        st, rep = nat.eligible_stations(inv, "dc_any", **kw)
        a = nat.run_accessibility(origins, st, P)
        bs = nat.coverage_by_state(a, origins, thr)
        for t in thr:
            sens.append({"variant": label, "threshold_km": t, "n_stations": len(st),
                         "share_pop_covered": bs[f"pop_within_{t:g}km"].sum() / bs["population"].sum()})
    write_table(pd.DataFrame(sens), tabs / "sensitivity_dc_any.csv")
    # inventory observability (REPORTED data quality; not uptime)
    inv2 = inv.copy()
    top = inv2.loc[inv2["in_scope_50_states_dc"], "operator"].value_counts().head(15).index
    inv2["operator_group"] = np.where(inv2["operator"].isin(top), inv2["operator"], "OTHER (outside top 15)")
    write_table(nat.inventory_observability(inv2, "state"), tabs / "observability_by_state.csv")
    write_table(nat.inventory_observability(inv2, "operator_group"), tabs / "observability_by_operator.csv")
    write_table(nat.inventory_observability(inv2, "charging_class"), tabs / "observability_by_charging_class.csv")
    m = build_file_manifest(inv_p, source_key="derived", source_name="tract accessibility run",
                            source_release="derived", access="derived", license_note=None,
                            origin="derived from AFDC snapshot + Census 2020 CenPop tracts", validation=notes)
    m["parameters"] = P
    write_manifest(m, root / "reports" / "run_manifests" / "national_accessibility_run.json")
    print("wrote tract_accessibility.csv and paper/tables/*.csv; potential/inventory-based, euclidean proxy")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    root = repo_root()
    cfg = load_yaml("accessibility.yaml")
    pot = cfg["potential"]
    if args.dry_run:
        st = make_stations()
        origins = make_origins(st)
        od = make_od(st, origins)
        status = make_status(st)
        out_dir, tag = root / "data" / "dry_run", "[DRY RUN, SYNTHETIC FIXTURES] "
    else:
        return run_national(root, cfg)
    st = compatible_stations(st, "CCS", public_only=pot["public_access_only"])
    ids = origins["origin_id"].tolist()
    res = potential_accessibility(od, st, ids, max_minutes=pot["max_travel_time_min"],
                                  beta=pot["decay_beta_per_min"])
    res["is_synthetic_fixture"] = bool(args.dry_run)
    write_table(res, out_dir / "accessibility_potential.csv")
    print(f"{tag}wrote accessibility_potential.csv ({len(res)} origins), potential/inventory-based")
    if status is not None:
        adj = status_adjusted_accessibility(
            od, st, status, ids, max_minutes=pot["max_travel_time_min"],
            beta=pot["decay_beta_per_min"],
            min_status_coverage=cfg["status_adjusted"]["min_status_coverage"])
        adj["is_synthetic_fixture"] = bool(args.dry_run)
        write_table(adj, out_dir / "accessibility_status_adjusted.csv")
        print(f"{tag}wrote accessibility_status_adjusted.csv "
              f"({int(adj['nearest_min_adj'].notna().sum())} origins above status-coverage floor)")
    else:
        print("status-adjusted accessibility skipped: no observed status table supplied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
