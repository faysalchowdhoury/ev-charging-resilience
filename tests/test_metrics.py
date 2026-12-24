import numpy as np
import pandas as pd
import pytest

from evresilience.metrics.accessibility import (
    potential_accessibility,
    status_adjusted_accessibility,
)
from evresilience.metrics.operational_availability import (
    InsufficientEvidence,
    operational_availability,
)
from evresilience.metrics.resilience import resilience_metrics
from evresilience.metrics.service_reliability import service_reliability, utilization_summary

W0 = pd.Timestamp("2022-01-01", tz="UTC")
W1 = pd.Timestamp("2022-01-02", tz="UTC")
STALE = pd.Timedelta(hours=24)


def _obs(rows):
    return pd.DataFrame(rows, columns=["port_id", "timestamp_utc", "status"])


def test_availability_unknown_not_recoded_as_up_or_down():
    obs = _obs([("p1", W0, "available"),
                ("p1", W0 + pd.Timedelta(hours=12), "unknown")])
    r = operational_availability(obs, 1, W0, W1, stale_after=STALE, min_coverage=0.4,
                                 evidence_class="reported")
    assert r.availability == 1.0                       # unknown time does not enter the ratio
    assert r.unknown_status_s == pytest.approx(12 * 3600)
    assert r.down_s == 0 and r.telemetry_coverage == pytest.approx(0.5)


def test_availability_down_and_planned_handling():
    obs = _obs([("p1", W0, "available"), ("p1", W0 + pd.Timedelta(hours=6), "down"),
                ("p1", W0 + pd.Timedelta(hours=12), "planned_outage"),
                ("p1", W0 + pd.Timedelta(hours=18), "occupied")])
    r = operational_availability(obs, 1, W0, W1, stale_after=STALE, min_coverage=0.9,
                                 evidence_class="observed")
    assert r.up_s == pytest.approx(12 * 3600) and r.down_s == pytest.approx(6 * 3600)
    assert r.planned_s == pytest.approx(6 * 3600)
    assert r.availability == pytest.approx(12 / 18)    # planned excluded from denominator


def test_availability_refuses_low_coverage_and_empty():
    obs = _obs([("p1", W0, "available")])
    with pytest.raises(InsufficientEvidence):          # 1 of 4 ports -> coverage .25
        operational_availability(obs, 4, W0, W1, stale_after=STALE, min_coverage=0.5,
                                 evidence_class="reported")
    with pytest.raises(InsufficientEvidence):
        operational_availability(obs.iloc[0:0], 1, W0, W1, stale_after=STALE, min_coverage=0.1,
                                 evidence_class="reported")


def test_stale_status_is_not_carried_forward():
    obs = _obs([("p1", W0, "available")])              # single obs, 24h window, 6h stale cap
    r = operational_availability(obs, 1, W0, W1, stale_after=pd.Timedelta(hours=6),
                                 min_coverage=0.2, evidence_class="reported")
    assert r.telemetry_coverage == pytest.approx(0.25)
    assert r.unobserved_s == pytest.approx(18 * 3600)


def test_no_session_interval_is_not_an_outage():
    sessions = pd.DataFrame({"site_id": ["s"], "connect_utc": [W0],
                             "disconnect_utc": [W1], "energy_kwh": [5.0]})
    with pytest.raises(InsufficientEvidence):          # sessions alone: no outcomes/eligibility
        service_reliability(sessions, min_eligible=1)
    u = utilization_summary(sessions)
    assert "availability" not in u and u["n_sessions"] == 1


def test_service_reliability_needs_both_outcomes():
    only_ok = pd.DataFrame({"outcome": ["success"] * 200, "eligible": True})
    with pytest.raises(InsufficientEvidence):
        service_reliability(only_ok, min_eligible=100)
    both = pd.DataFrame({"outcome": ["success"] * 180 + ["failed"] * 20 + ["unknown"] * 5,
                         "eligible": True})
    r = service_reliability(both, min_eligible=100)
    assert r.success_rate == pytest.approx(0.9) and r.n_unknown_excluded == 5
    assert 0 <= r.ci_low <= r.success_rate <= r.ci_high <= 1


def test_utilization_keeps_missing_energy_missing():
    s = pd.DataFrame({"connect_utc": [W0, W0], "disconnect_utc": [W1, pd.NaT],
                      "energy_kwh": [4.0, np.nan]})
    u = utilization_summary(s)
    assert u["n_energy_missing"] == 1 and u["n_duration_missing"] == 1


# ---- accessibility ---------------------------------------------------------------------
STATIONS = pd.DataFrame({"station_id": ["a", "b"], "n_ports": [2, 4]})
OD = pd.DataFrame({"origin_id": ["o1", "o1", "o2"], "station_id": ["a", "b", "a"],
                   "travel_time_min": [10.0, 20.0, 50.0]})


def test_adding_compatible_alternative_never_reduces_accessibility():
    base = potential_accessibility(OD, STATIONS, ["o1", "o2"], max_minutes=30, beta=0.1)
    st2 = pd.concat([STATIONS, pd.DataFrame({"station_id": ["c"], "n_ports": [3]})])
    od2 = pd.concat([OD, pd.DataFrame({"origin_id": ["o1", "o2"], "station_id": ["c", "c"],
                                       "travel_time_min": [5.0, 25.0]})])
    more = potential_accessibility(od2, st2, ["o1", "o2"], max_minutes=30, beta=0.1)
    assert (more["n_within"] >= base["n_within"]).all()
    assert (more["decay_sum"] >= base["decay_sum"]).all()
    assert (more["ports_within"] >= base["ports_within"]).all()
    assert (more["nearest_min"] <= base["nearest_min"]).all()


def test_accessibility_bounds_and_unreachable_is_nan_not_zero():
    r = potential_accessibility(OD, STATIONS, ["o1", "o2", "o3"], max_minutes=30, beta=0.1)
    assert (r["decay_sum"] >= 0).all()
    o2 = r.set_index("origin_id").loc["o2"]
    assert o2["n_within"] == 0 and o2["decay_sum"] == 0 and o2["nearest_min"] == 50.0
    assert np.isnan(r.set_index("origin_id").loc["o3", "nearest_min"])   # no OD row: unknown, not 0


def test_accessibility_decreases_with_travel_time():
    slow = OD.assign(travel_time_min=OD["travel_time_min"] + 5)
    a = potential_accessibility(OD, STATIONS, ["o1"], max_minutes=60, beta=0.1)["decay_sum"][0]
    b = potential_accessibility(slow, STATIONS, ["o1"], max_minutes=60, beta=0.1)["decay_sum"][0]
    assert b < a


def test_status_adjusted_uses_observed_status_only_and_respects_coverage():
    status = pd.DataFrame({"station_id": ["a", "b"], "status": ["down", "unknown"]})
    r = status_adjusted_accessibility(OD, STATIONS, status, ["o1", "o2"], max_minutes=30,
                                      beta=0.1, min_status_coverage=0.5).set_index("origin_id")
    assert r.loc["o1", "status_coverage"] == 0.5
    assert r.loc["o1", "n_within_adj"] == 1            # 'a' down removed; unknown 'b' kept
    assert np.isnan(r.loc["o2", "n_within_adj"])       # nothing in reach: no coverage, no claim
    strict = status_adjusted_accessibility(OD, STATIONS, status, ["o1"], max_minutes=30,
                                           beta=0.1, min_status_coverage=0.9)
    assert strict["n_within_adj"].isna().all()         # below coverage floor: no claim


# ---- resilience ------------------------------------------------------------------------
def _series(vals):
    t = pd.date_range("2022-01-01", periods=len(vals), freq="h", tz="UTC")
    return pd.Series(t), pd.Series(vals, dtype=float)


def test_resilience_metrics_known_curve():
    t, p = _series([1, 1, 0.5, 0.25, 0.5, 1, 1])
    r = resilience_metrics(t, p, baseline=1.0, disruption_start=t[2], disruption_end=t[4],
                           evidence_class="simulated")
    assert r.min_performance_rel == 0.25 and r.recovered and r.recovery_hours == 3
    # loss at hours 0..3 after start = .5,.75,.5,0 -> trapezoid = .625 + .625 + .25
    assert r.area_under_loss_rel_hours == pytest.approx(1.5)
    assert r.evidence_class == "simulated"


def test_resilience_unrecovered_is_censored_and_missing_not_interpolated():
    t, p = _series([1, 0.5, 0.6, 0.7])
    r = resilience_metrics(t, p, baseline=1.0, disruption_start=t[1], disruption_end=t[2],
                           evidence_class="observed")
    assert not r.recovered and r.recovery_hours is None
    t, p = _series([1, 0.5, np.nan, 0.9])
    with pytest.raises(ValueError):
        resilience_metrics(t, p, baseline=1.0, disruption_start=t[1], disruption_end=t[3],
                           evidence_class="observed")


def test_resilience_rejects_other_evidence_classes():
    t, p = _series([1, 0.5])
    with pytest.raises(ValueError):
        resilience_metrics(t, p, baseline=1.0, disruption_start=t[0], disruption_end=t[1],
                           evidence_class="modeled")
