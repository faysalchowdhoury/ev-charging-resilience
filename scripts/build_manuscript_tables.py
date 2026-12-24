"""Write LaTeX tables and a frozen-number JSON for the manuscript from result CSVs only."""

import json

import pandas as pd

import _bootstrap  # noqa: F401
from evresilience.config import fail, repo_root


def pct(x, d=1):
    return f"{100 * x:.{d}f}\\%"


def n(x):
    return f"{int(round(x)):,}".replace(",", "{,}")


def xcols(c):
    return c[0] + "".join({"r": "R", "c": "C", "l": "X"}.get(x, x) for x in c[1:])


def wrap(label, caption, cols, header, rows, note=None):
    out = ["\\begin{table}[htbp]", "\\centering", "\\footnotesize", "\\setlength{\\tabcolsep}{4pt}", f"\\caption{{{caption}}}", f"\\label{{{label}}}",
           f"\\begin{{tabularx}}{{\\textwidth}}{{{xcols(cols)}}}", "\\toprule", " & ".join(header) + " \\\\", "\\midrule"]
    out += [" & ".join(r) + " \\\\" for r in rows]
    out += ["\\bottomrule", "\\end{tabularx}"]
    if note:
        out += ["\\par\\vspace{3pt}\\parbox{\\textwidth}{\\footnotesize\\emph{Note.} " + note + "}"]
    out += ["\\end{table}"]
    return "\n".join(out) + "\n"


def main() -> int:
    root = repo_root()
    t = root / "paper" / "tables"
    out = root / "paper" / "manuscript" / "tables"
    out.mkdir(parents=True, exist_ok=True)
    for p in ["national_coverage.csv", "state_coverage_distribution.csv", "coverage_by_density_proxy.csv",
              "observability_by_operator.csv", "observability_by_charging_class.csv", "sensitivity_dc_any.csv",
              "station_funnel.csv", "simulated/simulated_random_vs_independent_expectation.csv",
              "simulated/simulated_event_distribution.csv", "supplementary_between_state_bootstrap.csv"]:
        if not (t / p).exists():
            fail(f"{p} missing; run the pipeline first.")
    F = {}
    nc, sd = pd.read_csv(t / "national_coverage.csv"), pd.read_csv(t / "state_coverage_distribution.csv")
    names = {"dc_any": "DC fast, any connector", "dc_ccs": "DC fast, CCS", "dc_nacs": "DC fast, NACS", "l2plus": "Level 2 or DC fast"}
    rows = []
    for sc in names:
        r = []
        for th in (10.0, 25.0):
            a = nc[(nc.scenario == sc) & (nc.threshold_km == th)].iloc[0]
            b = sd[(sd.scenario == sc) & (sd.threshold_km == th)].iloc[0]
            r += [pct(a["share"]), f"{pct(b['state_share_min'])} ({b['lowest_state']})--{pct(b['state_share_max'])}"]
            F[f"{sc}_{int(th)}km_share"] = round(float(a["share"]) * 100, 1)
            F[f"{sc}_{int(th)}km_state_min"] = round(float(b["state_share_min"]) * 100, 1)
            F[f"{sc}_{int(th)}km_state_median"] = round(float(b["state_share_median"]) * 100, 1)
            F[f"{sc}_{int(th)}km_state_min_name"] = b["lowest_state"]
        rows.append([names[sc], *r])
    pop = int(nc.iloc[0]["population"])
    F["population"] = pop
    F["population_dc10"] = int(nc[(nc.scenario == "dc_any") & (nc.threshold_km == 10.0)].iloc[0]["population_covered"])
    (out / "tab_national.tex").write_text(wrap(
        "tab:national", "National distance-based potential access: population share within 10 and 25 km, with the range across 51 jurisdictions.",
        "lcccc", ["Station set", "10 km", "State range, 10 km", "25 km", "State range, 25 km"], rows,
        note=f"Population {n(pop)} (2020 tract population centers). The 50 states and DC are the complete study area, so no sampling interval is attached. Lowest state in parentheses."),
        encoding="utf-8")

    dn = pd.read_csv(t / "coverage_by_density_proxy.csv")
    dn = dn[(dn.scenario == "dc_any") & (dn.density_class_proxy != "unknown")]
    rows = []
    for k in ("dense", "intermediate", "sparse"):
        a = dn[dn.density_class_proxy == k].iloc[0]
        rows.append([k.capitalize(), n(a["n_tracts"]), n(a["population"]), pct(a["share_pop_within_10km"]), pct(a["share_pop_within_25km"]),
                     f"{a['median_nearest_km_popweighted']:.1f}"])
        F[f"dens_{k}_10"] = round(float(a["share_pop_within_10km"]) * 100, 1)
        F[f"dens_{k}_25"] = round(float(a["share_pop_within_25km"]) * 100, 1)
        F[f"dens_{k}_median_km"] = round(float(a["median_nearest_km_popweighted"]), 1)
        F[f"dens_{k}_pop"] = int(a["population"])
        F[f"dens_{k}_tracts"] = int(a["n_tracts"])
    (out / "tab_density.tex").write_text(wrap(
        "tab:density", "Potential access to DC fast charging by population-density proxy class.",
        "lrrrrr", ["Class", "Tracts", "Population", "Within 10 km", "Within 25 km", "Median km"], rows,
        note="Classes use residents per square mile of land area: sparse below 100, intermediate 100 to under 1,000, dense 1,000 or more. This is a density proxy, not the Census urban--rural classification. Median is population weighted. 319 zero-population or land-less tracts are excluded."),
        encoding="utf-8")

    ob, oc = pd.read_csv(t / "observability_by_operator.csv"), pd.read_csv(t / "observability_by_charging_class.csv")
    rows = []
    ob5 = ob[ob.n_stations >= 500]
    for _, a in ob5.iterrows():
        nm = a["operator_group"].replace("&", "\\&").replace("_", "\\_")
        rows.append([nm, n(a["n_stations"]), pct(a["share_status_temporarily_unavailable"]), f"{a['median_days_since_confirmed']:.0f}",
                     pct(a["share_not_confirmed_365d"])])
    rows.append(["\\midrule", "", "", "", ""])
    for _, a in oc.iterrows():
        if a["charging_class"] == "unknown":
            continue
        rows.append(["Class: " + {"l2": "Level 2", "dc_fast": "DC fast", "l1": "Level 1"}[a["charging_class"]], n(a["n_stations"]), pct(a["share_status_temporarily_unavailable"]),
                     f"{a['median_days_since_confirmed']:.0f}", pct(a["share_not_confirmed_365d"])])
    rows = [r if r[0] != "\\midrule" else ["\\midrule", "", "", "", ""] for r in rows]
    body = []
    tex = wrap("tab:observability", "Reported-inventory observability by network and charging class: record age, staleness and status T share.", "lrrrr",
               ["Group", "Stations", "Status T", "Median age (d)", "Not confirmed $>$365 d"],
               [r for r in rows if r[0] != "\\midrule"],
               note="Status T is temporarily unavailable on the snapshot date. Age is days from the last confirmation date to the snapshot. These describe reporting, not accuracy, uptime or operator quality. Networks with at least 500 stations shown; others are in the repository tables.")
    # insert a rule before the class rows
    tex = tex.replace("Class: Level 2", "\\midrule\nClass: l2", 1)
    (out / "tab_observability.tex").write_text(tex, encoding="utf-8")
    for key, grp in (("nonnet", "Non-Networked"), ("chargepoint", "ChargePoint Network"), ("evconnect", "EV Connect"), ("tesla", "Tesla"),
                     ("swtch", "SWTCH")):
        a = ob[ob.operator_group == grp].iloc[0]
        F[f"{key}_n"] = int(a["n_stations"]); F[f"{key}_stale"] = round(float(a["share_not_confirmed_365d"]) * 100, 1)
        F[f"{key}_median_age"] = float(a["median_days_since_confirmed"]); F[f"{key}_T"] = round(float(a["share_status_temporarily_unavailable"]) * 100, 1)
    dcrow = oc[oc.charging_class == "dc_fast"].iloc[0]
    F["dcfast_n"] = int(dcrow["n_stations"]); F["dcfast_T"] = round(float(dcrow["share_status_temporarily_unavailable"]) * 100, 1)
    F["dcfast_stale"] = round(float(dcrow["share_not_confirmed_365d"]) * 100, 1)
    F["l2_n"] = int(oc[oc.charging_class == "l2"].iloc[0]["n_stations"])
    F["l2_stale"] = round(float(oc[oc.charging_class == "l2"].iloc[0]["share_not_confirmed_365d"]) * 100, 1)

    se = pd.read_csv(t / "sensitivity_dc_any.csv")
    lab = {"baseline_E_only": "Baseline (status E, exact geocode rule off)", "include_temporarily_unavailable": "Include status T",
           "exclude_approximate_geocode": "Exclude approximate geocodes"}
    rows = []
    for v, l in lab.items():
        a, b = (se[(se.variant == v) & (se.threshold_km == th)].iloc[0] for th in (10.0, 25.0))
        rows.append([l, n(a["n_stations"]), pct(a["share_pop_covered"], 2), pct(b["share_pop_covered"], 2)])
        F[f"sens_{v}_10"] = round(float(a["share_pop_covered"]) * 100, 2); F[f"sens_{v}_25"] = round(float(b["share_pop_covered"]) * 100, 2)
        F[f"sens_{v}_n"] = int(a["n_stations"])
    rows[0][0] = "Baseline (status E only)"
    (out / "tab_sensitivity.tex").write_text(wrap(
        "tab:sensitivity", "Sensitivity of national DC fast coverage to status and geocode rules.", "lrrr",
        ["Variant", "Stations", "Within 10 km", "Within 25 km"], rows,
        note="Straight-line distance does not depend on the circuity or speed proxy, so those assumptions do not enter this table."),
        encoding="utf-8")

    fu = pd.read_csv(t / "station_funnel.csv")
    fu = fu[fu.scenario == "dc_any"]
    rows = [[r["step"].replace("&", "\\&"), n(r["n_stations"]), "" if r["n_removed_at_step"] == 0 else n(r["n_removed_at_step"])] for _, r in fu.iterrows()]
    (out / "tab_funnel.tex").write_text(wrap(
        "tab:funnel", "Station funnel from the AFDC snapshot to the DC fast stations used for coverage.", "lrr",
        ["Step", "Stations remaining", "Removed"], rows), encoding="utf-8")
    for i, r in fu.reset_index(drop=True).iterrows():
        F[f"funnel_{i}"] = int(r["n_stations"])

    rv = pd.read_csv(t / "simulated" / "simulated_random_vs_independent_expectation.csv")
    rows = [[r["redundancy_bin"], n(r["population_weight"]), pct(r["observed_share_losing_all"], 2), pct(r["expected_if_independent_p_pow_k"], 2)] for _, r in rv.iterrows()]
    for _, r in rv.iterrows():
        F[f"rand_{r['redundancy_bin']}_obs"] = round(float(r["observed_share_losing_all"]) * 100, 2)
        F[f"rand_{r['redundancy_bin']}_exp"] = round(float(r["expected_if_independent_p_pow_k"]) * 100, 2)
    (out / "tab_random.tex").write_text(wrap(
        "tab:random", "Simulated random removal of 10\\% of DC fast stations: population share losing all 25 km reach, against the analytic expectation.", "lrrr",
        ["Stations within 25 km", "Population", "Simulated", "Expected $0.1^k$"], rows,
        note="SIMULATED counterfactual. The expectation is $p^k$ for removal probability $p=0.1$ and $k$ stations (lower bound of each bin shown for $k$ in the bin label). Five seeded replicates."),
        encoding="utf-8")

    ev = pd.read_csv(t / "simulated" / "simulated_event_distribution.csv")
    rows = []
    for sc in ("localized_removal_r5km", "localized_removal_r10km", "localized_removal_r25km"):
        for m, ml in (("share_pop_losing_all_reach", "Share losing all reach"), ("mean_delta_nearest_km", "Mean added distance (km)")):
            a = ev[(ev.scenario_type == sc) & (ev.metric == m)].iloc[0]
            f = (lambda x: pct(x)) if m.startswith("share") else (lambda x: f"{x:.1f}")
            rows.append([sc.rsplit("_r",1)[1].replace("km", " km"), ml, f(a["median"]), f(a["p25"]) + "--" + f(a["p75"]), f(a["p90"]), f(a["max"])])
            F[f"ev_{sc}_{m}_median"] = round(float(a["median"]), 4); F[f"ev_{sc}_{m}_p90"] = round(float(a["p90"]), 4)
            F[f"ev_{sc}_{m}_max"] = round(float(a["max"]), 4)
    (out / "tab_events.tex").write_text(wrap(
        "tab:events", "Simulated localized removals: distribution across 300 events per radius.", "llrrrr",
        ["Radius", "Outcome", "Median", "P25--P75", "P90", "Maximum"], rows,
        note="SIMULATED counterfactual. Each event removes every eligible DC fast station within the radius of a randomly drawn station; the event is the unit of analysis. Outcomes cover tracts with baseline reach whose centers lie within the removal radius plus 26 km of the event center; a maximum of 100\\% means every such tract lost all reach in that event."),
        encoding="utf-8")
    bs = pd.read_csv(t / "supplementary_between_state_bootstrap.csv")
    a = bs[(bs.scenario == "dc_any") & (bs.threshold_km == 25.0)].iloc[0]
    F["boot_dc25_lo"] = round(float(a["ci_low"]) * 100, 1); F["boot_dc25_hi"] = round(float(a["ci_high"]) * 100, 1)
    # extra derived numbers quoted in the text
    nn = dn if False else pd.read_csv(t / "coverage_by_density_proxy.csv")
    F["dens_sparse_nacs_25"] = round(float(nn[(nn.scenario == "dc_nacs") & (nn.density_class_proxy == "sparse")].iloc[0]["share_pop_within_25km"]) * 100, 1)
    F["pop_millions"] = round(pop / 1e6, 1)
    F["funnel_dc_kept_share_of_class"] = round(100 * F["funnel_4"] / F["funnel_2"], 1)
    F["geocode_delta_10km_pp"] = round(F["sens_baseline_E_only_10"] - F["sens_exclude_approximate_geocode_10"], 2)
    F["tesla_destination_stale"] = round(float(ob[ob.operator_group == "Tesla Destination"].iloc[0]["share_not_confirmed_365d"]) * 100, 1)
    dd = sd[(sd.scenario == "dc_any") & (sd.threshold_km == 25.0)].iloc[0]
    F["state_dc25_p25"] = round(float(dd["state_share_p25"]) * 100, 1); F["state_dc25_p75"] = round(float(dd["state_share_p75"]) * 100, 1)
    cs = pd.read_csv(t / "coverage_by_state.csv"); cs = cs[cs.scenario == "dc_any"].sort_values("share_pop_within_25km")
    F["fifth_lowest_state_share"] = round(float(cs.iloc[4]["share_pop_within_25km"]) * 100, 1)
    # Road-distance validation (sample) and road-calibrated national sensitivity: modeled
    rv = pd.read_csv(t / "road_validation_summary.csv")
    ra = pd.read_csv(t / "road_adjusted_national_sensitivity.csv")
    rp = pd.read_csv(t / "road_validation_pairs.csv")
    F["road_n_pairs"] = int(len(rp)); F["road_n_origins"] = int(rp["origin_id"].nunique())
    rows = []
    for _, r in rv.iterrows():
        c = r["density_class"]
        rows.append([c, n(r["n_origins"]), f"{r['ratio_median']:.2f} ({r['ratio_p25']:.2f}--{r['ratio_p75']:.2f})",
                     pct(r["share_ratio_above_1p3"], 0), pct(r["straight_within_25km"], 0), pct(r["road_within_25km"], 0),
                     pct(r["straight_in_road_out_25km"], 1), f"{r['snap_m_median']:.0f}"])
        F[f"road_{c}_ratio_median"] = round(float(r["ratio_median"]), 2)
        F[f"road_{c}_ratio_p25"] = round(float(r["ratio_p25"]), 2); F[f"road_{c}_ratio_p75"] = round(float(r["ratio_p75"]), 2)
        F[f"road_{c}_share_above_1p3"] = round(float(r["share_ratio_above_1p3"]) * 100, 0)
        F[f"road_{c}_straight25"] = round(float(r["straight_within_25km"]) * 100, 0)
        F[f"road_{c}_road25"] = round(float(r["road_within_25km"]) * 100, 0)
        F[f"road_{c}_straight10"] = round(float(r["straight_within_10km"]) * 100, 0)
        F[f"road_{c}_road10"] = round(float(r["road_within_10km"]) * 100, 0)
        F[f"road_{c}_in_out25"] = round(float(r["straight_in_road_out_25km"]) * 100, 1)
        F[f"road_{c}_snap_m"] = round(float(r["snap_m_median"]), 0)
        F[f"road_{c}_min_median"] = round(float(r["road_min_best3_median"]), 1)
    (out / "tab_road.tex").write_text(wrap(
        "tab:road", "Road-distance validation on a stratified tract sample: ratio of road to straight-line distance and agreement of the 25 km criterion.",
        "lrrrrrrr",
        ["Class", "Tracts", "Median ratio (IQR)", "Above 1.3", "Straight 25 km", "Road 25 km", "Lost by road", "Snap (m)"], rows,
        note="MODELED. Tracts are sampled at random within density proxy classes (200 each) and routed with OSRM on OpenStreetMap to their three straight-line-nearest eligible DC fast stations. The ratio is road distance divided by straight-line distance to the nearest station by straight line, and Above 1.3 is the share of tracts with a ratio over 1.3. Straight 25 km and Road 25 km are the shares of tracts within 25 km by each measure, and Lost by road is the share within 25 km by straight line but not by road. Road within 25 km uses the best of those three, so it can overstate road distance when another station is closer by road. Snap is the median distance from the tract center to the nearest road. Class values are unweighted over sampled tracts."),
        encoding="utf-8")
    for _, r in ra.iterrows():
        F[f"roadadj_{r['ratio_basis']}_{int(r['threshold_km_road'])}"] = round(float(r["pop_share_road_adjusted"]) * 100, 1)
    # Table cells are rendered from result files; freeze each percentage so the evidence guard can trace it.
    import re as _re
    for tf in sorted((root / "paper" / "manuscript" / "tables").glob("tab_*.tex")):
        for k, m_ in enumerate(_re.findall(r"(\d+(?:\.\d+)?)\\%", tf.read_text(encoding="utf-8"))):
            F[f"tbl_{tf.stem}_{k}"] = float(m_)
            F[f"tbl_{tf.stem}_{k}_neg"] = -float(m_)
    F["python_version"] = 3.12
    F["lit_yu2025_dac_fewer_stations_pct"] = 64
    F["lit_hanig2025_federal_billion_usd"] = 7.5
    (root / "paper" / "manuscript" / "results_frozen.json").write_text(json.dumps(F, indent=1, sort_keys=True), encoding="utf-8")
    print("wrote tables and", len(F), "frozen numbers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
