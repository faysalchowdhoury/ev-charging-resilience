from datetime import UTC, datetime

import pandas as pd
import pytest
from pydantic import ValidationError

from evresilience.fixtures import make_od, make_origins, make_stations
from evresilience.guards import FixtureLeakError, guard_empirical_write
from evresilience.models.scenario_simulation import (
    assert_all_simulated,
    localized_removal_ids,
    simulate_removal,
)
from evresilience.models.spatiotemporal import build_spatiotemporal_model, deep_learning_gate
from evresilience.schemas.common import AccessibilityOdInterval, SimulationScenarioResult
from evresilience.schemas.outage import CountyOutageInterval
from evresilience.schemas.status import PortStatus, normalize_status

T = datetime(2022, 1, 1, tzinfo=UTC)


def test_unmapped_or_missing_status_is_unknown_not_up_or_down():
    m = {"E": "available", "P": "occupied", "T": "down"}
    assert normalize_status("E", m) is PortStatus.AVAILABLE
    for raw in (None, float("nan"), "", "??", "Temporarily Unavailable"):
        assert normalize_status(raw, m) is PortStatus.UNKNOWN


def test_county_outage_cannot_carry_port_or_station_labels(prov):
    ok = CountyOutageInterval(county_fips="12345", interval_start_utc=T, timezone_original="UTC",
                              customers_out=10, **prov)
    assert ok.scope == "county_aggregate"
    for extra in ({"port_id": "p1"}, {"station_id": "s1"}, {"port_outage": True}):
        with pytest.raises(ValidationError):
            CountyOutageInterval(county_fips="12345", interval_start_utc=T,
                                 timezone_original="UTC", **extra, **prov)


def test_missing_customers_out_is_not_zero(prov):
    r = CountyOutageInterval(county_fips="12345", interval_start_utc=T, timezone_original="UTC",
                             **prov)
    assert r.customers_out is None


def test_simulation_record_must_be_simulated(prov):
    kw = dict(scenario_id="s", scenario_type="station_removal", scenario_params={"n": 1},
              metric_name="m", metric_baseline=1.0, metric_scenario=0.5)
    SimulationScenarioResult(**{**prov, "evidence_class": "simulated"}, **kw)
    for bad in ("observed", "modeled", "reported"):
        with pytest.raises(ValidationError):
            SimulationScenarioResult(**{**prov, "evidence_class": bad}, **kw)


def test_accessibility_records_cannot_claim_observed_or_simulated(prov):
    kw = dict(origin_id="o", station_id="s", interval_start_utc=T, travel_time_basis="user_supplied",
              accessibility_type="potential_inventory")
    AccessibilityOdInterval(**{**prov, "evidence_class": "modeled"}, **kw)
    for bad in ("observed", "simulated"):
        with pytest.raises(ValidationError):
            AccessibilityOdInterval(**{**prov, "evidence_class": bad}, **kw)


def test_simulation_outputs_are_labelled_simulated():
    st = make_stations()
    od = make_od(st, make_origins(st))
    removed = localized_removal_ids(st, 40.04, -99.96, 8)
    out = simulate_removal(od, st, sorted(od["origin_id"].unique()), removed, scenario_id="x",
                           scenario_type="localized_removal", max_minutes=30, beta=0.1, seed=1)
    assert_all_simulated(out)
    assert removed and (out["evidence_class"] == "simulated").all()
    assert out["relative_loss"].dropna().between(0, 1).all()
    with pytest.raises(ValueError):
        assert_all_simulated(out.assign(evidence_class="observed"))


def test_removing_stations_never_increases_potential_accessibility():
    st = make_stations()
    od = make_od(st, make_origins(st))
    out = simulate_removal(od, st, sorted(od["origin_id"].unique()), ["S00", "S11"],
                           scenario_id="x", scenario_type="station_removal",
                           max_minutes=30, beta=0.1)
    assert (out["decay_sum_after"] <= out["decay_sum_before"] + 1e-12).all()


def test_simulated_rows_blocked_from_empirical_paths(tmp_path):
    from evresilience.config import repo_root
    df = pd.DataFrame({"evidence_class": ["simulated"], "x": [1]})
    with pytest.raises(FixtureLeakError):
        guard_empirical_write(df, repo_root() / "data" / "processed" / "t.csv")
    guard_empirical_write(df, repo_root() / "data" / "simulated" / "t.csv")   # allowed


def test_deep_learning_gate_blocks_without_conditions():
    g = deep_learning_gate(n_sites=10, median_steps_per_site=10, target_is_observed_and_defined=False,
                           baselines_implemented_and_reported=False, documented_rationale=None,
                           spatial_holdout_available=False, temporal_holdout_available=False,
                           min_sites=200, min_steps_per_site=2000)
    assert not g.passed and len(g.reasons) == 7
    with pytest.raises(RuntimeError):
        build_spatiotemporal_model(g)


def test_simulated_dir_accepts_only_simulated_rows():
    from evresilience.config import repo_root
    root = repo_root()
    ok = pd.DataFrame({"evidence_class": ["simulated"], "x": [1]})
    guard_empirical_write(ok, root / "paper" / "tables" / "simulated" / "t.csv")
    for bad in (pd.DataFrame({"evidence_class": ["observed"], "x": [1]}), pd.DataFrame({"x": [1]})):
        with pytest.raises(FixtureLeakError):
            guard_empirical_write(bad, root / "paper" / "tables" / "simulated" / "t.csv")
    with pytest.raises(FixtureLeakError):   # still blocked outside the simulated/ folder
        guard_empirical_write(ok, root / "paper" / "tables" / "t.csv")
