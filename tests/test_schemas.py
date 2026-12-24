from datetime import UTC, date, datetime, timedelta, timezone

import pandas as pd
import pytest
from pydantic import ValidationError

from evresilience.harmonization.temporal_alignment import to_utc_with_flags
from evresilience.schemas.common import EvidenceClass, RecordBase
from evresilience.schemas.outage import CountyOutageInterval
from evresilience.schemas.sessions import ChargingSession
from evresilience.schemas.station import StationInventorySnapshot
from evresilience.schemas.traffic import TrafficTmcInterval

T = datetime(2022, 1, 1, tzinfo=UTC)


def test_required_provenance_fields(prov):
    bad = dict(prov)
    del bad["source_release"]
    with pytest.raises(ValidationError):
        RecordBase(**bad)


def test_evidence_class_enum_values():
    assert {e.value for e in EvidenceClass} == {
        "observed", "reported", "inferred", "modeled", "simulated", "missing", "unknown"}


def test_station_ranges(prov):
    ok = StationInventorySnapshot(station_id="a", snapshot_date=date(2026, 12, 1),
                                  latitude=40, longitude=-100, state="ZA", n_ports=2, **prov)
    assert ok.n_ports == 2
    for kw in ({"latitude": 91}, {"longitude": -181}, {"n_ports": -1}, {"state": "zz"},
               {"county_fips": "123"}):
        with pytest.raises(ValidationError):
            StationInventorySnapshot(station_id="a", snapshot_date=date(2026, 12, 1),
                                     **{**kw}, **prov)


def test_missing_values_are_none_not_zero(prov):
    s = StationInventorySnapshot(station_id="a", snapshot_date=date(2026, 12, 1), **prov)
    assert s.n_ports is None and s.latitude is None


def test_naive_and_non_utc_timestamps_rejected(prov):
    with pytest.raises(ValidationError):
        CountyOutageInterval(county_fips="12345", interval_start_utc=datetime(2022, 1, 1),
                             timezone_original="UTC", **prov)
    est = timezone(timedelta(hours=-5))
    with pytest.raises(ValidationError):
        CountyOutageInterval(county_fips="12345", interval_start_utc=datetime(2022, 1, 1, tzinfo=est),
                             timezone_original="UTC", **prov)


def test_session_time_order(prov):
    with pytest.raises(ValidationError):
        ChargingSession(site_id="s", session_id="x", timezone_original="UTC",
                        connect_utc=T, disconnect_utc=T - timedelta(hours=1), **prov)


def test_fixture_flag_must_match_source_name(prov):
    with pytest.raises(ValidationError):
        RecordBase(**{**prov, "is_synthetic_fixture": False})
    with pytest.raises(ValidationError):
        RecordBase(**{**prov, "source_name": "AFDC", "is_synthetic_fixture": True})


def test_probe_missing_cannot_be_zero_speed_or_observed(prov):
    with pytest.raises(ValidationError):
        TrafficTmcInterval(tmc_id="t", interval_seconds=300, timezone_original="UTC",
                           timestamp_utc=T, probe_missing=True, speed_mph=0.0,
                           **{**prov, "evidence_class": "missing"})
    with pytest.raises(ValidationError):
        TrafficTmcInterval(tmc_id="t", interval_seconds=300, timezone_original="UTC",
                           timestamp_utc=T, probe_missing=True, **prov)  # observed + missing


def test_dst_spring_forward_and_fall_back_are_not_guessed():
    s = pd.Series(["2022-03-13 02:30:00",   # nonexistent in US/Eastern
                   "2022-11-06 01:30:00",   # ambiguous
                   "2022-07-01 12:00:00",   # normal EDT = UTC-4
                   "2022-01-01 12:00:00",   # normal EST = UTC-5
                   "garbage"])
    r = to_utc_with_flags(s, "US/Eastern")
    assert list(r["tz_quality_flag"]) == [
        "nonexistent_dst", "ambiguous_dst", "ok", "ok", "unparseable_or_missing"]
    assert r["timestamp_utc"].iloc[2] == pd.Timestamp("2022-07-01 16:00", tz="UTC")
    assert r["timestamp_utc"].iloc[3] == pd.Timestamp("2022-01-01 17:00", tz="UTC")
    assert r["timestamp_utc"].iloc[[0, 1, 4]].isna().all()
