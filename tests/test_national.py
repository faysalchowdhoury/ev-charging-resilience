import numpy as np
import pandas as pd
import pytest

from evresilience import national as nat
from evresilience.ingestion.afdc_loader import AfdcLoader


def test_census_header_mismatch_fails_loudly(tmp_path):
    cp, gz = tmp_path / "c.txt", tmp_path / "g.txt"
    cp.write_text("A,B\n1,2\n")
    gz.write_text("x\ty\n1\t2\n")
    with pytest.raises(nat.HeaderMismatch):
        nat.load_tract_origins(cp, gz)


def test_origins_water_only_tract_density_is_nan_not_zero(tmp_path):
    cp, gz = tmp_path / "c.txt", tmp_path / "g.txt"
    cp.write_text("STATEFP,COUNTYFP,TRACTCE,POPULATION,LATITUDE,LONGITUDE\n"
                  "01,001,000100,100,+32.0,-86.0\n01,001,000200,0,+32.1,-86.1\n", encoding="utf-8-sig")
    gz.write_text("USPS\tGEOID\tALAND\tAWATER\tALAND_SQMI\tAWATER_SQMI\tINTPTLAT\tINTPTLONG  \n"
                  "AL\t01001000100\t1\t1\t0.05\t0\t32.0\t-86.0\n"
                  "AL\t01001000200\t0\t1\t0.0\t1\t32.1\t-86.1\n")
    o = nat.load_tract_origins(cp, gz).set_index("origin_id")
    assert o.loc["01001000100", "density_class_proxy"] == "dense"
    assert np.isnan(o.loc["01001000200", "density_per_sqmi"])
    assert o.loc["01001000200", "density_class_proxy"] == "unknown"


def test_weighted_quantile_and_redundancy_bins():
    assert nat.weighted_quantile(np.array([1.0, 2.0, 3.0]), np.array([1.0, 1.0, 8.0]), 0.5) == 3.0
    assert np.isnan(nat.weighted_quantile(np.array([np.nan]), np.array([1.0]), 0.5))
    b = nat.redundancy_bin(pd.Series([1, 3, 7, 12, 40]))
    assert list(b.astype(str)) == ["1", "2-4", "5-9", "10-19", "20+"]


def _inv():
    return pd.DataFrame({
        "station_id": ["a", "b", "c", "d"], "in_scope_50_states_dc": [True, True, True, False],
        "status_code": ["E", "T", "E", "E"], "public_access": [True, True, False, True],
        "latitude": [40.0] * 4, "longitude": [-100.0] * 4,
        "connector_types": ["J1772COMBO", "TESLA", "J1772", "J1772COMBO"],
        "ev_dc_fast": [4, 2, np.nan, 4], "ev_level2": [np.nan, np.nan, 6, np.nan],
        "quality_flags": ["", "", "", ""],
    })


def test_station_eligibility_documents_exclusions():
    st, rep = nat.eligible_stations(_inv(), "dc_any")
    assert list(st["station_id"]) == ["a"] and rep["in_scope"] == 3      # T, private, out-of-scope excluded
    st2, _ = nat.eligible_stations(_inv(), "dc_any", include_temporarily_unavailable=True)
    assert set(st2["station_id"]) == {"a", "b"}
    nacs, _ = nat.eligible_stations(_inv(), "dc_nacs", include_temporarily_unavailable=True)
    assert list(nacs["station_id"]) == ["b"]


def test_afdc_loader_derivations_keep_missing_missing():
    raw = pd.DataFrame({
        "ID": ["1", "2"], "Latitude": ["40.0", ""], "Longitude": ["-100.0", ""], "State": ["PR", "CA"],
        "EV Network": ["N", "N"], "Status Code": ["E", "T"], "Access Code": ["public", "public"],
        "Restricted Access": ["false", None], "EV Level1 EVSE Num": [None, None],
        "EV Level2 EVSE Num": ["2", None], "EV DC Fast Count": [None, None],
        "EV Connector Types": ["J1772", None], "Geocode Status": ["GPS", "200-5"], "Open Date": [None, None],
        "Date Last Confirmed": [None, None], "Updated At": ["2026-08-07 18:57:47 UTC", None],
        "Fuel Type Code": ["ELEC", "ELEC"], "Country": ["US", "US"], "Facility Type": [None, None]})
    from evresilience.config import load_yaml
    cm = load_yaml("datasets.yaml")["sources"]["afdc_current"]["column_map"]
    out = AfdcLoader(column_map=cm, schema_verified=True).to_canonical(raw).set_index("station_id")
    assert out.loc["1", "n_ports"] == 2 and np.isnan(out.loc["2", "n_ports"])
    assert not bool(out.loc["1", "in_scope_50_states_dc"])                      # PR is a territory
    assert pd.isna(out.loc["2", "public_access"])                               # unknown restriction stays NA
    assert "lat_lon_missing" in out.loc["2", "quality_flags"]
    assert out.loc["1", "charging_class"] == "l2" and out.loc["2", "charging_class"] == "unknown"


def test_funnel_final_count_equals_eligible_station_count():
    inv = _inv()
    f = nat.station_funnel(inv)
    for sc in nat.SCENARIOS:
        final = f[f["scenario"] == sc].iloc[-1]["n_stations"]
        assert final == len(nat.eligible_stations(inv, sc)[0]), sc
    assert (f["n_removed_at_step"] >= 0).all()


def test_funnel_removals_sum_to_total_drop():
    f = nat.station_funnel(_inv())
    for _sc, g in f.groupby("scenario"):
        assert g.iloc[0]["n_stations"] - g.iloc[-1]["n_stations"] == g["n_removed_at_step"].sum()


def _loss_frame():
    return pd.DataFrame({
        "scenario_type": ["station_removal"] * 4, "scenario_id": ["s"] * 4,
        "origin_id": list("abcd"), "population": [100.0, 100.0, 100.0, 100.0],
        "n_within_25km_before": [1, 1, 2, 3], "n_within_25km_after": [0, 1, 2, 3],
        "nearest_km_before": [1.0, 1.0, 1.0, 1.0], "nearest_km_after": [30.0, 1.0, 1.0, 1.0],
        "lost_all_reach": [True, False, False, False],
        "redundancy_bin": nat.redundancy_bin(pd.Series([1, 1, 2, 3])),
    })


def test_burden_stats_and_independence_check():
    loss = _loss_frame().assign(delta_nearest_km=lambda d: nat.delta_nearest(d))
    b = nat.burden_stats(loss)
    assert b["share_pop_losing_all_reach"] == 0.25 and b["share_pop_delta_gt_10km"] == 0.25
    assert b["mean_delta_nearest_km"] == pytest.approx(29.0 / 4)
    chk = nat.independent_removal_check(_loss_frame(), 0.1).set_index("redundancy_bin")
    assert chk.loc["1", "observed_share_losing_all"] == 0.5
    assert chk.loc["1", "expected_if_independent_p_pow_k"] == pytest.approx(0.1)
    assert chk.loc["2-4", "expected_if_independent_p_pow_k"] == pytest.approx(0.0055)


def test_event_distribution_uses_events_as_units():
    ev = pd.DataFrame({"scenario_type": ["x"] * 3, "scenario_id": list("abc"),
                       "share_pop_losing_all_reach": [0.0, 0.0, 1.0], "mean_delta_nearest_km": [1.0, 2.0, 3.0],
                       "share_pop_delta_gt_10km": [0.0, 0.0, 0.5]})
    d = nat.summarize_event_distribution(ev).set_index("metric")
    assert d.loc["share_pop_losing_all_reach", "n_events"] == 3 and d.loc["share_pop_losing_all_reach", "median"] == 0.0
