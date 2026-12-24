"""--stage train: baselines/models with temporal and spatial holdouts.
--stage stress: SIMULATED station-removal scenarios (written only to simulated-labelled tables).
--dry-run uses synthetic fixtures; its outputs are pipeline smoke checks, not results."""

import argparse

import numpy as np
import pandas as pd

import _bootstrap  # noqa: F401
from evresilience.config import fail, load_yaml, repo_root
from evresilience.evaluation.calibration import coverage_by_group
from evresilience.evaluation.leakage import assert_no_identity_features, write_split_manifest
from evresilience.evaluation.spatial_transfer import group_holdout_split
from evresilience.evaluation.temporal_backtest import assert_temporal_isolation, chronological_split
from evresilience.fixtures import make_od, make_origins, make_site_hour_panel, make_stations
from evresilience.guards import write_table
from evresilience.metrics.accessibility import compatible_stations
from evresilience.models.baselines import GlobalMeanBaseline, TimeOfWeekBaseline
from evresilience.models.scenario_simulation import (
    assert_all_simulated,
    localized_removal_ids,
    simulate_removal,
)
from evresilience.models.tabular import make_random_forest, make_ridge
from evresilience.models.uncertainty import SplitConformal


def run_train(dry: bool) -> None:
    root = repo_root()
    cfg = load_yaml("experiment_reliability.yaml")
    if dry:
        df, out_dir, tag = make_site_hour_panel(), root / "data" / "dry_run", "[DRY RUN, SYNTHETIC] "
        t_end, v_end = "2022-02-06T23:59:59Z", "2022-02-20T23:59:59Z"
    else:
        p = root / "data" / "processed" / "site_hour_panel.csv"
        if not p.exists():
            fail(f"{p.relative_to(root)} missing. A site-time panel with an OBSERVED target is "
                 "required before training (see reports/source_audit/go_no_go.md).")
        df, out_dir, tag = pd.read_csv(p, parse_dates=["ts_utc"]), root / "data" / "processed", ""
        t_end, v_end = cfg["splits"]["temporal"]["train_end"], cfg["splits"]["temporal"]["val_end"]
    splits = chronological_split(df, "ts_utc", train_end=t_end, val_end=v_end,
                                 purge_gap=pd.Timedelta(days=cfg["splits"]["temporal"]["purge_gap_days"]
                                                        if not dry else 1))
    assert_temporal_isolation(splits, "ts_utc")
    tr, va, te = splits["train"], splits["val"], splits["test"]
    if min(len(tr), len(va), len(te)) == 0:
        fail("a chronological partition is empty; adjust split boundaries to the data's real span")
    write_split_manifest({k: v.index.astype(str) for k, v in splits.items()},
                         root / "reports" / "run_manifests"
                         / f"{'dry_run_' if dry else ''}temporal_split_manifest.json",
                         {"kind": "temporal", "dry_run": dry})
    feats = ["hour", "dow"]
    assert_no_identity_features(feats)
    y = "sessions"
    rows = []

    def mae(a, b):
        return float(np.mean(np.abs(np.asarray(a) - np.asarray(b))))

    g = GlobalMeanBaseline().fit(tr[y])
    rows.append(("global_mean", "temporal_test", mae(te[y], g.predict(len(te)))))
    tow = TimeOfWeekBaseline("UTC").fit(tr["ts_utc"], tr[y])
    rows.append(("time_of_week", "temporal_test", mae(te[y], tow.predict(te["ts_utc"]))))
    ridge = make_ridge().fit(tr[feats], tr[y])
    rows.append(("ridge", "temporal_test", mae(te[y], ridge.predict(te[feats]))))
    rf = make_random_forest(seed=cfg["splits"]["spatial"]["seed"], n_estimators=60).fit(tr[feats], tr[y])
    rows.append(("random_forest", "temporal_test", mae(te[y], rf.predict(te[feats]))))
    # separate spatial holdout (whole sites), no identity features
    s_tr, s_te = group_holdout_split(df, "site_id", test_frac=0.25,
                                     seed=cfg["splits"]["spatial"]["seed"])
    tow_s = TimeOfWeekBaseline("UTC").fit(s_tr["ts_utc"], s_tr[y])
    rows.append(("time_of_week", "site_holdout", mae(s_te[y], tow_s.predict(s_te["ts_utc"]))))
    write_split_manifest({"train_sites": s_tr["site_id"].unique(), "test_sites": s_te["site_id"].unique()},
                         root / "reports" / "run_manifests" / f"{'dry_run_' if dry else ''}site_split_manifest.json",
                         {"kind": "site_holdout", "dry_run": dry})
    # conformal: calibration = val, evaluated on test (disjoint by time)
    cp = SplitConformal().fit(va[y].to_numpy(), ridge.predict(va[feats]),
                              cfg["uncertainty"]["conformal_alpha"],
                              cal_ids=va.index.to_numpy())
    lo, hi = cp.interval(ridge.predict(te[feats]), test_ids=te.index.to_numpy())
    cov = coverage_by_group(te[y].to_numpy(), lo, hi, te["state"],
                            nominal=1 - cfg["uncertainty"]["conformal_alpha"])
    res = pd.DataFrame(rows, columns=["model", "evaluation", "mae"])
    res["is_synthetic_fixture"] = dry
    res["target"] = "sessions_per_site_hour (utilization, not reliability)"
    write_table(res, out_dir / "train_results.csv")
    cov["is_synthetic_fixture"] = dry
    write_table(cov, out_dir / "conformal_coverage_by_state.csv")
    print(f"{tag}wrote train_results.csv ({len(res)} rows) and conformal_coverage_by_state.csv")
    if dry:
        print("NOTE: dry-run numbers come from synthetic data and are NOT findings.")


def run_stress(dry: bool) -> None:
    root = repo_root()
    acc, rcfg = load_yaml("accessibility.yaml")["potential"], load_yaml("resilience.yaml")["simulation"]
    if dry:
        st = make_stations()
        od = make_od(st, make_origins(st))
        out_dir, tag = root / "data" / "dry_run", "[DRY RUN, SYNTHETIC] "
    else:
        return run_national_stress(root)
    st = compatible_stations(st, "CCS", public_only=acc["public_access_only"])
    origins = sorted(od["origin_id"].unique())
    frames = []
    for r in rcfg["localized_radius_km"]:
        c = st.iloc[len(st) // 2]
        removed = localized_removal_ids(st, c["latitude"], c["longitude"], r)
        frames.append(simulate_removal(od, st, origins, removed, scenario_id=f"loc_r{r}",
                                       scenario_type="localized_removal",
                                       max_minutes=acc["max_travel_time_min"],
                                       beta=acc["decay_beta_per_min"], seed=rcfg["seed"]))
    out = pd.concat(frames, ignore_index=True)
    assert_all_simulated(out)
    out["is_synthetic_fixture"] = dry
    write_table(out, out_dir / "scenario_results.csv")
    print(f"{tag}wrote scenario_results.csv ({len(out)} rows), evidence_class=simulated")


def run_national_stress(root) -> None:
    """SIMULATED removals on the real DC-fast inventory. Outputs only under */simulated/."""
    from evresilience import national as nat
    from evresilience.harmonization.spatial_linkage import haversine_km
    from evresilience.ingestion.afdc_loader import STATES_AND_DC
    from evresilience.models.scenario_simulation import localized_removal_ids, random_removal_ids

    P = {**load_yaml("accessibility.yaml")["potential"], **load_yaml("accessibility.yaml")["national"]}
    sim = load_yaml("resilience.yaml")["simulation"]
    inv_p = root / "data" / "processed" / "station_inventory_snapshot.csv"
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    for p in (inv_p, cp, gz):
        if not p.exists():
            fail(f"{p.relative_to(root)} missing; run `make panel` first.")
    inv = pd.read_csv(inv_p, low_memory=False)
    origins = nat.in_scope_origins(nat.load_tract_origins(cp, gz), STATES_AND_DC)
    st, _ = nat.eligible_stations(inv, "dc_any")
    st = st[st["n_ports"].notna()].reset_index(drop=True)
    before = nat.run_accessibility(origins, st, P)
    rc = "n_within_25km"
    frames = []
    for seed in range(sim["seed"], sim["seed"] + 5):      # 5 seeded replicates of 10% random removal
        removed = random_removal_ids(st, 0.10, seed)
        after = nat.run_accessibility(origins, st[~st["station_id"].isin(removed)], P)
        f = nat.removal_loss_table(before, after, origins, f"random10pct_seed{seed}", rc)
        frames.append(f.assign(scenario_type="station_removal"))
        print(f"random 10% removal seed={seed}: removed {len(removed)} stations")
    rng = np.random.default_rng(sim["seed"])
    centers = st.iloc[rng.choice(len(st), size=sim["n_localized_centers"], replace=False)]
    for r in sim["localized_radius_km"]:
        for _, c in centers.iterrows():
            removed = localized_removal_ids(st, c["latitude"], c["longitude"], r)
            d = haversine_km(origins["latitude"], origins["longitude"], c["latitude"], c["longitude"])
            sub = origins[d <= r + P["radius_km"] + 1].reset_index(drop=True)
            if sub.empty:
                continue
            after = nat.run_accessibility(sub, st[~st["station_id"].isin(removed)], P)
            f = nat.removal_loss_table(before[before["origin_id"].isin(sub["origin_id"])], after, sub,
                                       f"localized_r{r:g}km_center{c['station_id']}", rc)
            frames.append(f.assign(scenario_type=f"localized_removal_r{r:g}km"))
    loss = pd.concat(frames, ignore_index=True)
    loss["is_synthetic_fixture"] = False
    write_table(loss, root / "data" / "simulated" / "tract_removal_losses.csv")
    sim_dir = root / "paper" / "tables" / "simulated"
    def label(df, note):
        df = df.copy()
        df["evidence_class"] = "simulated"
        df["is_synthetic_fixture"] = False
        df["note"] = note
        return df
    note = "counterfactual removal on inventory-based potential accessibility; not observed outages"
    write_table(label(nat.summarize_losses(loss), note), sim_dir / "simulated_loss_by_redundancy.csv")
    write_table(label(nat.summarize_burden_by_bin(loss), note), sim_dir / "simulated_travel_burden_by_redundancy.csv")
    events = nat.summarize_by_event(loss)
    write_table(label(events, note), sim_dir / "simulated_event_level.csv")
    write_table(label(nat.summarize_event_distribution(events), note), sim_dir / "simulated_event_distribution.csv")
    write_table(label(nat.independent_removal_check(loss, 0.10), "design check: random removal vs analytic p^k"),
                sim_dir / "simulated_random_vs_independent_expectation.csv")
    print(f"wrote {len(loss)} simulated tract-scenario rows and a redundancy summary (evidence_class=simulated)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["train", "stress"], required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    (run_train if a.stage == "train" else run_stress)(a.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
