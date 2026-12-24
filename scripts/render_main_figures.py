"""Composite main-text figures (two panels), built only from result files.

main2_inequality: (a) distance ECDF by density proxy, (b) state spread by station set.
main4_road_validation: (a) straight-line vs road distance for the validation sample, (b) road/straight ratio by class.
main5_simulation: (a) random-removal loss vs analytic expectation, (b) localized-event spread. Both SIMULATED.
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import _bootstrap  # noqa: F401
from evresilience import national as nat
from evresilience.config import fail, repo_root
from evresilience.viz.publication_plots import apply_style, mark_simulated, save_figure

COL = {"dense": "#5E81AC", "intermediate": "#88C0D0", "sparse": "#D08770"}


def panel(ax, s):
    ax.text(-0.02, 1.04, s, transform=ax.transAxes, fontsize=10, fontweight="bold", va="bottom", ha="right")


def main() -> int:
    root = repo_root()
    t, fd, nd = root / "paper" / "tables", root / "paper" / "figures", root / "paper" / "exhibit_notes"
    acc = root / "data" / "processed" / "tract_accessibility.csv"
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    need = [acc, cp, gz, t / "coverage_by_state.csv", t / "national_coverage.csv", t / "road_validation_pairs.csv",
            t / "simulated" / "simulated_random_vs_independent_expectation.csv",
            t / "simulated" / "simulated_event_distribution.csv"]
    for p in need:
        if not p.exists():
            fail(f"{p.relative_to(root)} missing.")
    apply_style()
    # ---- Fig. main2: inequality
    o = nat.load_tract_origins(cp, gz)[["origin_id", "population", "density_class_proxy"]]
    a = pd.read_csv(acc, dtype={"origin_id": str})
    a = a[a["scenario"] == "dc_any"].merge(o, on="origin_id", how="inner")
    a = a[a["density_class_proxy"].isin(COL) & (a["population"] > 0)]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.3), gridspec_kw={"width_ratios": [1.15, 1]})
    for k in ("dense", "intermediate", "sparse"):
        g = a[a["density_class_proxy"] == k].sort_values("nearest_km")
        ax1.step(g["nearest_km"], g["population"].cumsum() / g["population"].sum(), where="post",
                 color=COL[k], lw=1.6, label=k)
    ax1.set_xscale("symlog", linthresh=1)
    ax1.set_xlim(0, 300)
    ax1.set_xlabel("Straight-line distance to nearest\neligible DC fast station (km)")
    ax1.set_ylabel("Cumulative share of population")
    for x in (10, 25):
        ax1.axvline(x, color="#4C566A", lw=0.6, ls=":")
    ax1.legend(frameon=False, loc="lower right", fontsize=7.5, title="Density proxy class", title_fontsize=7.5)
    panel(ax1, "a")
    sb = pd.read_csv(t / "coverage_by_state.csv")
    nat_ = pd.read_csv(t / "national_coverage.csv")
    nat25 = nat_[nat_["threshold_km"] == 25.0]
    names = {"dc_any": "DC fast\n(any)", "dc_ccs": "DC fast\n(CCS)", "dc_nacs": "DC fast\n(NACS)", "l2plus": "Level 2\nor DC fast"}
    for i, sc in enumerate(names):
        v = sb.loc[sb["scenario"] == sc, "share_pop_within_25km"].sort_values().to_numpy()
        xs = i + (np.arange(len(v)) / max(len(v) - 1, 1) - 0.5) * 0.5
        ax2.scatter(xs, v, s=7, color="#8FA1B3", linewidths=0, label="state" if i == 0 else None)
        ax2.hlines(np.median(v), i - 0.28, i + 0.28, color="#4C566A", lw=1.2, label="state median" if i == 0 else None)
        nv = nat25.loc[nat25["scenario"] == sc, "share"].iloc[0]
        ax2.scatter([i], [nv], marker="D", s=22, color="#8B0000", zorder=3, label="national" if i == 0 else None)
    ax2.set_xticks(range(4), list(names.values()), fontsize=7)
    ax2.set_ylabel("Share of state population within 25 km")
    ax2.legend(frameon=False, loc="lower left", fontsize=7)
    panel(ax2, "b")
    save_figure(fig, "fig_main2_inequality", fd, nd,
                caption="Potential access to public DC fast charging. (a) Population-weighted distribution of straight-line "
                        "distance to the nearest eligible station by density proxy class; dotted lines mark 10 and 25 km. "
                        "(b) Share of each jurisdiction's population within 25 km by station set; points are the 50 states and "
                        "DC, bars are medians, diamonds the national share. No interval is drawn because the jurisdictions are "
                        "the whole study area.",
                evidence_class="modeled (inventory-based potential accessibility)", source_files=[acc, t / "coverage_by_state.csv"])
    # ---- Fig. main4: road validation
    p = pd.read_csv(t / "road_validation_pairs.csv", dtype={"origin_id": str})
    p = p[(p["osrm_code"] == "Ok") & (p["rank"] == 1)].dropna(subset=["road_km"])
    p = p[p["straight_km"] > 0.05]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.3), gridspec_kw={"width_ratios": [1.15, 1]})
    for k in ("dense", "intermediate", "sparse"):
        g = p[p["density_class"] == k]
        ax1.scatter(g["straight_km"], g["road_km"], s=6, alpha=0.5, color=COL[k], linewidths=0, label=k)
    lim = [0.1, max(p["straight_km"].max(), p["road_km"].max()) * 1.2]
    ax1.plot(lim, lim, color="#2E3440", lw=0.8, label="equal")
    ax1.plot(lim, [1.3 * x for x in lim], color="#8B0000", lw=0.8, ls="--", label="1.3 x straight")
    ax1.set_xscale("log"); ax1.set_yscale("log"); ax1.set_xlim(lim); ax1.set_ylim(lim)
    ax1.set_xlabel("Straight-line distance (km)")
    ax1.set_ylabel("Road distance (km)")
    ax1.legend(frameon=False, fontsize=7, loc="upper left")
    panel(ax1, "a")
    data = [p.loc[p["density_class"] == k, "road_km"] / p.loc[p["density_class"] == k, "straight_km"]
            for k in ("dense", "intermediate", "sparse")]
    bp = ax2.boxplot(data, tick_labels=["dense", "intermediate", "sparse"], showfliers=False, patch_artist=True,
                     medianprops={"color": "#2E3440"})
    for b, k in zip(bp["boxes"], ("dense", "intermediate", "sparse"), strict=True):
        b.set_facecolor(COL[k]); b.set_edgecolor("#2E3440")
    ax2.axhline(1.3, color="#8B0000", lw=0.8, ls="--")
    ax2.set_ylabel("Road / straight-line distance")
    ax2.set_xlabel("Density proxy class")
    panel(ax2, "b")
    save_figure(fig, "fig_main4_road_validation", fd, nd,
                caption="Validation of straight-line distance against road routing for a stratified sample of tracts. Each point "
                        "is a tract routed to its nearest eligible DC fast station by straight line. (a) Road versus straight-line "
                        "distance; the dashed line is the 1.3 circuity factor assumed in the travel-time proxy. (b) Ratio of road to "
                        "straight-line distance by density proxy class (boxes show quartiles; whiskers 1.5 times the interquartile "
                        "range). Road distances come from the public OSRM server on OpenStreetMap data and are modeled, not observed.",
                evidence_class="modeled (road routing, sample)", source_files=[t / "road_validation_pairs.csv"])
    # ---- Fig. main5: simulation
    r = pd.read_csv(t / "simulated" / "simulated_random_vs_independent_expectation.csv")
    e = pd.read_csv(t / "simulated" / "simulated_event_distribution.csv")
    e = e[(e["metric"] == "share_pop_losing_all_reach") & e["scenario_type"].str.startswith("localized")]
    e = e.assign(r=e["scenario_type"].str.extract(r"r(\d+)km")[0].astype(int)).sort_values("r")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.3))
    ax1.bar(r["redundancy_bin"].astype(str), r["observed_share_losing_all"], color="#4C566A")
    ax1.scatter(range(len(r)), r["expected_if_independent_p_pow_k"], marker="_", s=420, color="#8B0000", zorder=3,
                label="expected, independent removal")
    ax1.set_xlabel("DC fast stations within 25 km before removal")
    ax1.set_ylabel("Population share losing all reach")
    ax1.legend(frameon=False, fontsize=7, loc="upper right", bbox_to_anchor=(1.0, 0.86))
    mark_simulated(ax1)
    panel(ax1, "a")
    x = np.arange(len(e))
    ax2.vlines(x, e["p25"], e["p90"], color="#5E81AC", lw=1.0, label="P25 to P90")
    ax2.vlines(x, e["p25"], e["p75"], color="#2E3440", lw=5, label="P25 to P75")
    ax2.scatter(x, e["median"], color="#FFFFFF", edgecolor="#2E3440", zorder=4, s=28, label="median")
    ax2.scatter(x, e["max"], marker="^", color="#8B0000", zorder=4, s=24, label="maximum")
    ax2.set_xticks(x, [f"{k} km" for k in e["r"]])
    ax2.set_xlabel("Removal radius around a randomly chosen station")
    ax2.set_ylabel("Share of nearby population losing all reach")
    ax2.set_ylim(-0.04, 1.3)
    ax2.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax2.legend(frameon=False, fontsize=7, loc="center left", bbox_to_anchor=(0.0, 0.62))
    mark_simulated(ax2)
    panel(ax2, "b")
    save_figure(fig, "fig_main5_simulation", fd / "simulated", nd,
                caption="SIMULATED counterfactuals, not observed outages. (a) Population share losing all 25 km reach when 10% of "
                        "DC fast stations are removed independently at random, by baseline stations nearby; markers show the analytic "
                        "expectation 0.1^k. (b) Spread across 300 station-centered localized removals per radius of the share of "
                        "nearby population losing all reach.",
                evidence_class="simulated", source_files=[t / "simulated" / "simulated_random_vs_independent_expectation.csv",
                                                           t / "simulated" / "simulated_event_distribution.csv"])
    print("rendered main figures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
