"""Render figures from result files only. --dry-run renders synthetic outputs into data/dry_run/."""

import argparse

import pandas as pd

import _bootstrap  # noqa: F401
from evresilience.config import fail, repo_root
from evresilience.viz.publication_plots import (
    bar_by_group,
    barh_sorted,
    distribution,
    save_figure,
    state_strip,
)


def render_real(root) -> int:
    t, fd, nd = root / "paper" / "tables", root / "paper" / "figures", root / "paper" / "exhibit_notes"
    need = [t / "coverage_by_state.csv", t / "national_coverage.csv", t / "observability_by_operator.csv",
            t / "simulated" / "simulated_random_vs_independent_expectation.csv"]
    for p in need:
        if not p.exists():
            fail(f"{p.relative_to(root)} missing; run `make panel` and `make stress` first.")
    snap = "AFDC snapshot retrieved 2026-12-23 (reported inventory); Census 2020 tract population centers."
    s = pd.read_csv(need[0])
    s = s[s["scenario"] == "dc_any"]
    fig = barh_sorted(s, "state", "share_pop_within_25km", xlabel="Share of population within 25 km",
                      title="Potential access to public DC fast charging")
    save_figure(fig, "fig1_state_dc_fast_potential_access", fd, nd,
                caption="Share of 2020 population (tract population centers) within 25 km straight-line of at least "
                        "one public, unrestricted, reported-operating DC fast station, by state (50 states + DC). "
                        "Potential, inventory-based accessibility with a straight-line proxy; operational status, "
                        "road time and congestion are not applied.",
                evidence_class="modeled (inventory-based potential accessibility)", source_files=[need[0]],
                extra_notes=snap)
    c = pd.read_csv(need[1])
    sb = pd.read_csv(t / "coverage_by_state.csv")
    sb = sb.assign(state_share=sb["share_pop_within_25km"])
    nat25 = c[c["threshold_km"] == 25.0]
    nm = {"dc_any": "DC fast\n(any connector)", "dc_ccs": "DC fast\n(CCS)", "dc_nacs": "DC fast\n(NACS)", "l2plus": "Level 2 or\nDC fast"}
    nat25 = nat25.assign(scenario=nat25["scenario"].map(nm))
    sb = sb.assign(scenario=sb["scenario"].map(nm))
    fig = state_strip(sb, nat25, group="scenario", value="state_share", nat_value="share",
                      ylabel="Share of state population within 25 km",
                      title="State variation in potential access")
    save_figure(fig, "fig2_state_variation_potential_access", fd, nd,
                caption="Each grey point is one of the 50 states or DC: the share of its population within 25 km of a "
                        "compatible public station, by charger scenario. The bar is the state median; the diamond is "
                        "the national population-weighted share. No confidence interval is drawn because the states "
                        "are the complete study area, not a sample.",
                evidence_class="modeled (inventory-based potential accessibility)", source_files=[t / "coverage_by_state.csv", need[1]],
                extra_notes=snap)
    o = pd.read_csv(need[2])
    o = o[o["n_stations"] >= 500]
    fig = barh_sorted(o, "operator_group", "share_not_confirmed_365d",
                      xlabel="Share of records not re-confirmed in 365 days",
                      title="Age of last confirmation, by network")
    save_figure(fig, "fig3_inventory_staleness_by_operator", fd, nd,
                caption="Share of stations whose AFDC record was last confirmed more than 365 days before the snapshot, "
                        "for networks with at least 500 in-scope stations. This is the age of the last confirmation record "
                        "only. It is not data accuracy, operator quality or reliability, and the AFDC confirmation process "
                        "for automated feeds is unverified; AFDC provides no port-status time series.",
                evidence_class="reported (inventory data quality)", source_files=[need[2]], extra_notes=snap)
    r = pd.read_csv(need[3])
    fig = bar_by_group(r, "redundancy_bin", "observed_share_losing_all",
                       ylabel="Population share losing all reach",
                       title="Random 10% DC-fast removal (5 seeded replicates)", simulated=True,
                       xlabel="DC fast stations within 25 km before removal")
    ax = fig.axes[0]
    ax.scatter(range(len(r)), r["expected_if_independent_p_pow_k"], marker="_", s=420, color="#8B0000",
               zorder=3, label="analytic expectation, independent removal")
    ax.legend(frameon=False, loc="center right", fontsize=7)
    save_figure(fig, "fig4_simulated_loss_by_redundancy", fd / "simulated", nd,
                caption="SIMULATED counterfactual, design-dependent baseline: population share (tracts with baseline reach) "
                        "losing all reach within 25 km when 10% of public DC fast stations are removed independently at "
                        "random, by baseline stations within 25 km (bars) against the analytic expectation 0.1^k "
                        "(markers). Not an observed outage.",
                evidence_class="simulated", source_files=[need[3]], extra_notes=snap)
    print("rendered 4 figures (+ sidecar notes) to paper/figures (fig4 under paper/figures/simulated)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root = repo_root()
    if a.dry_run:
        res, sim = root / "data" / "dry_run", root / "data" / "dry_run"
        fig_dir, note_dir = root / "data" / "dry_run" / "figures", root / "data" / "dry_run" / "exhibit_notes"
        prefix, ev_tag = "SYNTHETIC_", "synthetic fixture (not data)"
    else:
        return render_real(root)
    acc, scen = res / "accessibility_potential.csv", sim / "scenario_results.csv"
    for p in (acc, scen):
        if not p.exists():
            fail(f"{p.relative_to(root)} missing; cannot render figures without result files.")
    d = pd.read_csv(acc)
    fig = distribution(d, "decay_sum", xlabel="Decay-weighted potential accessibility",
                       title="Potential (inventory-based) accessibility")
    save_figure(fig, f"{prefix}fig_potential_accessibility", fig_dir, note_dir,
                caption="Distribution of inventory-based potential accessibility across origins. "
                        "Operational status is not applied.",
                evidence_class=ev_tag or "modeled (inventory-based, potential)", source_files=[acc])
    s = pd.read_csv(scen)
    agg = s.groupby("scenario_id", as_index=False)["relative_loss"].mean()
    fig = bar_by_group(agg, "scenario_id", "relative_loss", ylabel="Mean relative loss",
                       title="Accessibility loss under localized station removal", simulated=True)
    save_figure(fig, f"{prefix}fig_simulated_loss", fig_dir, note_dir,
                caption="Mean relative loss in potential accessibility under SIMULATED localized "
                        "station removal. Counterfactual; not an observed outage.",
                evidence_class=ev_tag or "simulated", source_files=[scen])
    print(f"rendered 2 figures (+ sidecar notes) to {fig_dir.relative_to(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
