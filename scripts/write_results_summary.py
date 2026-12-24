"""Generate reports/results_summary.md strictly from result tables (no hand-typed numbers)."""

import pandas as pd

import _bootstrap  # noqa: F401
from evresilience.config import fail, repo_root


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def main() -> int:
    root = repo_root()
    t, ts = root / "paper" / "tables", root / "paper" / "tables" / "simulated"
    names = {"nat": t / "national_coverage.csv", "dist": t / "state_coverage_distribution.csv",
             "boot": t / "supplementary_between_state_bootstrap.csv", "funnel": t / "station_funnel.csv",
             "dens": t / "coverage_by_density_proxy.csv", "sens": t / "sensitivity_dc_any.csv",
             "state": t / "coverage_by_state.csv", "op": t / "observability_by_operator.csv",
             "cls": t / "observability_by_charging_class.csv", "exp": ts / "simulated_random_vs_independent_expectation.csv",
             "evd": ts / "simulated_event_distribution.csv", "burden": ts / "simulated_travel_burden_by_redundancy.csv"}
    for p in names.values():
        if not p.exists():
            fail(f"{p.relative_to(root)} missing; run make panel and make stress first.")
    d = {k: pd.read_csv(v) for k, v in names.items()}
    L = ["# Results summary (generated from result tables; do not edit by hand)", "",
         "Data: AFDC electric-station snapshot (reported inventory, retrieved 2026-12-23) and Census 2020 tract "
         "population centers. Accessibility is **distance-based potential accessibility** (straight-line, inventory "
         "only: no road network, congestion, or operational status). Counterfactual results are **simulated**.", "",
         "Scope: this file summarizes the straight-line national analysis, observability and the first simulations. "
         "The road validation, OSM cross-check, simulation sensitivity and Figure 1 manifests are in `paper/tables` and "
         "`reports/pipeline`; the manuscript tables are the reference for those.", "",
         "## 1. National distance-based potential accessibility (descriptive; no interval)", "",
         "The 50 states and DC are the complete study area, so the national figures are population-weighted "
         "descriptive statistics, not sample estimates.", "",
         "| Scenario | Within 10 km | Within 25 km | State range at 25 km (min–median–max) |", "|---|---|---|---|"]
    for sc, g in d["nat"].groupby("scenario", sort=False):
        a, b = (g[g["threshold_km"] == x].iloc[0] for x in (10.0, 25.0))
        s = d["dist"][(d["dist"]["scenario"] == sc) & (d["dist"]["threshold_km"] == 25.0)].iloc[0]
        L.append(f"| {sc} | {pct(a.share)} ({int(a.population_covered):,} of {int(a.population):,}) | {pct(b.share)} | "
                 f"{pct(s.state_share_min)} ({s.lowest_state}) – {pct(s.state_share_median)} – {pct(s.state_share_max)} ({s.highest_state}) |")
    L += ["", "A between-state bootstrap is kept only as a supplementary analysis "
          "(`supplementary_between_state_bootstrap.csv`): it assumes a hypothetical state superpopulation and is "
          "not a sampling confidence interval.", "",
          "### Density-proxy gap (DC fast, any connector; NOT the Census urban/rural classification)", "",
          "| Density class | Population | Within 10 km | Within 25 km |", "|---|---|---|---|"]
    for r in d["dens"][d["dens"]["scenario"] == "dc_any"].dropna(subset=["share_pop_within_25km"]).itertuples():
        L.append(f"| {r.density_class_proxy} | {int(r.population):,} | {pct(r.share_pop_within_10km)} | {pct(r.share_pop_within_25km)} |")
    s = d["state"][d["state"]["scenario"] == "dc_any"].sort_values("share_pop_within_25km")
    L += ["", "Lowest states within 25 km (DC fast): " + ", ".join(f"{r.state} {pct(r.share_pop_within_25km)}" for r in s.head(5).itertuples()),
          "", "Highest: " + ", ".join(f"{r.state} {pct(r.share_pop_within_25km)}" for r in s.tail(5).itertuples()), "",
          "### Station funnel (how each scenario's stations are derived from the raw file)", "",
          "| Scenario | Step | Stations | Removed at step |", "|---|---|---|---|"]
    for r in d["funnel"].itertuples():
        L.append(f"| {r.scenario} | {r.step} | {r.n_stations:,} | {r.n_removed_at_step:,} |")
    L += ["", "### Sensitivity (DC fast, any connector)", "",
          "| Variant | Threshold | Stations | Population covered |", "|---|---|---|---|"]
    for r in d["sens"].itertuples():
        L.append(f"| {r.variant} | {r.threshold_km:g} km | {r.n_stations:,} | {pct(r.share_pop_covered)} |")
    L += ["", "## 2. Observability of the REPORTED inventory (not operations)", "",
          "AFDC has no port-status time series, so uptime and service reliability are not computable from it. "
          "'Not confirmed >365 d' is the age of the last confirmation record. It is **not** data accuracy, operator "
          "quality or reliability, and the confirmation process for automated feeds is unverified. 'Status T' is a "
          "snapshot share of stations reported temporarily unavailable, not a historical outage rate.", "",
          "| Network (≥500 stations) | Stations | Status T (snapshot) | Not confirmed >365 d | Median days since confirmed |",
          "|---|---|---|---|---|"]
    for r in d["op"][d["op"]["n_stations"] >= 500].itertuples():
        L.append(f"| {r.operator_group} | {r.n_stations:,} | {pct(r.share_status_temporarily_unavailable)} | "
                 f"{pct(r.share_not_confirmed_365d)} | {r.median_days_since_confirmed:.0f} |")
    L += ["", "| Charging class | Stations | Status T (snapshot) | Not confirmed >365 d |", "|---|---|---|---|"]
    for r in d["cls"].itertuples():
        L.append(f"| {r.charging_class} | {r.n_stations:,} | {pct(r.share_status_temporarily_unavailable)} | {pct(r.share_not_confirmed_365d)} |")
    L += ["", "## 3. SIMULATED disruption (counterfactual; not observed outages)", "",
          "### 3a. Random 10% removal is a design-dependent baseline", "",
          "With independent removal at probability p, a tract with k reachable stations loses all of them with "
          "probability p^k. Observed results sit on that analytic expectation, so they are not an empirical finding "
          "about network resilience.", "",
          "| Baseline stations within 25 km | Population | Observed share losing all reach | Analytic p^k expectation |",
          "|---|---|---|---|"]
    for r in d["exp"].itertuples():
        L.append(f"| {r.redundancy_bin} | {int(r.population_weight):,} | {pct(r.observed_share_losing_all)} | {pct(r.expected_if_independent_p_pow_k)} |")
    L += ["", "### 3b. Localized removal, EXPLORATORY: distribution across disruption events", "",
          "Each event removes every DC fast station within the stated radius of a randomly drawn station. "
          "The unit of analysis is the event; pooled redundancy bins are dominated by a few events and are not "
          "interpreted. Population = people in tracts that had baseline reach and lie within the event's footprint.", "",
          "| Scenario | Metric | Events | Median | P25 | P75 | P90 | Max |", "|---|---|---|---|---|---|---|---|"]
    for r in d["evd"].itertuples():
        f = (lambda v: f"{v:.1f} km") if r.metric == "mean_delta_nearest_km" else pct
        L.append(f"| {r.scenario_type} | {r.metric} | {r.n_events} | {f(r.median)} | {f(r.p25)} | {f(r.p75)} | {f(r.p90)} | {f(r.max)} |")
    L += ["", "### 3c. Travel burden: change in distance to the nearest remaining DC fast station", "",
          "Computed over tracts that had baseline reach. Δ = nearest distance after minus before (straight-line km).", "",
          "| Scenario | Baseline stations within 25 km | Population | Lose all reach | Mean Δ (km) | P90 Δ (km) | Δ > 10 km |",
          "|---|---|---|---|---|---|---|"]
    for r in d["burden"].itertuples():
        L.append(f"| {r.scenario_type} | {r.redundancy_bin} | {int(r.population):,} | {pct(r.share_pop_losing_all_reach)} | "
                 f"{r.mean_delta_nearest_km:.2f} | {r.p90_delta_nearest_km:.2f} | {pct(r.share_pop_delta_gt_10km)} |")
    out = root / "reports" / "results_summary.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
