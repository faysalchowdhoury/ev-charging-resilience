"""Extra manuscript figures built from result files only (ECDF by density proxy; per-event simulated spread)."""


import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import _bootstrap  # noqa: F401
from evresilience import national as nat
from evresilience.config import fail, repo_root
from evresilience.viz.publication_plots import apply_style, mark_simulated, save_figure

STATES_AND_DC = None


def main() -> int:
    root = repo_root()
    t, fd, nd = root / "paper" / "tables", root / "paper" / "figures", root / "paper" / "exhibit_notes"
    acc = root / "data" / "processed" / "tract_accessibility.csv"
    cp = root / "data" / "raw" / "census" / "CenPop2020_Mean_TR.txt"
    gz = root / "data" / "raw" / "census" / "2020_Gaz_tracts_national.txt"
    ev = t / "simulated" / "simulated_event_distribution.csv"
    for p in (acc, cp, gz, ev):
        if not p.exists():
            fail(f"{p.relative_to(root)} missing; run the panel and stress steps first.")
    apply_style()
    o = nat.load_tract_origins(cp, gz)[["origin_id", "population", "density_class_proxy"]]
    a = pd.read_csv(acc, dtype={"origin_id": str})
    a = a[a["scenario"] == "dc_any"].merge(o, on="origin_id", how="inner")
    a = a[a["density_class_proxy"].isin(["dense", "intermediate", "sparse"]) & (a["population"] > 0)]
    colors = {"dense": "#5E81AC", "intermediate": "#88C0D0", "sparse": "#D08770"}
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    for k in ("dense", "intermediate", "sparse"):
        g = a[a["density_class_proxy"] == k].sort_values("nearest_km")
        cw = g["population"].cumsum() / g["population"].sum()
        ax.step(g["nearest_km"], cw, where="post", color=colors[k], lw=1.6, label=f"{k} (n={len(g):,} tracts)")
    ax.set_xscale("symlog", linthresh=1)
    ax.set_xlim(0, 300)
    ax.set_xlabel("Straight-line distance to nearest eligible DC fast station (km)")
    ax.set_ylabel("Cumulative share of population")
    ax.axvline(10, color="#4C566A", lw=0.6, ls=":")
    ax.axvline(25, color="#4C566A", lw=0.6, ls=":")
    ax.legend(frameon=False, loc="lower right", fontsize=8, title="Density proxy class")
    save_figure(fig, "fig5_distance_ecdf_by_density", fd, nd,
                caption="Population-weighted cumulative distribution of straight-line distance from tract population "
                        "centers to the nearest public, unrestricted, reported-operating DC fast station, by density "
                        "proxy class. Dotted lines mark 10 km and 25 km. Density classes are population per square "
                        "mile of land area (sparse below 100, intermediate 100 to under 1,000, dense 1,000 or more), "
                        "not the Census urban/rural classification. Distances are potential, inventory-based, not road time.",
                evidence_class="modeled (inventory-based potential accessibility)", source_files=[acc, cp, gz])
    e = pd.read_csv(ev)
    e = e[(e["metric"] == "share_pop_losing_all_reach") & e["scenario_type"].str.startswith("localized")]
    e = e.assign(r=e["scenario_type"].str.extract(r"r(\d+)km")[0].astype(int)).sort_values("r")
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    x = np.arange(len(e))
    ax.vlines(x, e["p25"], e["p90"], color="#5E81AC", lw=1.0, label="P25 to P90")
    ax.vlines(x, e["p25"], e["p75"], color="#2E3440", lw=5, label="P25 to P75")
    ax.scatter(x, e["median"], color="#FFFFFF", edgecolor="#2E3440", zorder=4, s=28, label="median")
    ax.scatter(x, e["max"], marker="^", color="#8B0000", zorder=4, s=24, label="maximum")
    ax.set_xticks(x, [f"{r} km" for r in e["r"]])
    ax.set_xlabel("Removal radius around a randomly chosen station")
    ax.set_ylabel("Share of nearby population losing all reach")
    ax.set_ylim(-0.04, 1.22)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.legend(frameon=False, fontsize=7, loc="center left", bbox_to_anchor=(0.0, 0.55))
    mark_simulated(ax)
    save_figure(fig, "fig6_simulated_localized_event_spread", fd / "simulated", nd,
                caption="SIMULATED counterfactual: distribution across 300 station-centered localized removals per radius of "
                        "the share of population that loses all DC fast reach within 25 km. Each event is the unit of analysis, computed over tracts within the removal radius plus 26 km of the event center. "
                        "Events are exploratory random draws, not forecasts or observed outages.",
                evidence_class="simulated", source_files=[ev])
    print("rendered fig5, fig6")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
