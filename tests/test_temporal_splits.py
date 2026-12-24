import pandas as pd
import pytest

from evresilience.evaluation.leakage import (
    LeakageError,
    assert_features_not_after_target,
    assert_no_future_named_features,
)
from evresilience.evaluation.temporal_backtest import assert_temporal_isolation, chronological_split
from evresilience.harmonization.station_history import (
    NoSnapshotAvailable,
    reconstruct_inventory_asof,
)
from evresilience.harmonization.temporal_alignment import asof_join_no_future
from evresilience.models.baselines import TimeOfWeekBaseline


def _df():
    t = pd.date_range("2022-01-01", periods=30, freq="D", tz="UTC")
    return pd.DataFrame({"ts": t, "y": range(30), "session_id": [f"s{i}" for i in range(30)]})


def test_chronological_partitions_do_not_overlap_in_time():
    sp = chronological_split(_df(), "ts", train_end="2022-01-10T23:59:59Z",
                             val_end="2022-01-20T23:59:59Z", purge_gap=pd.Timedelta(days=1))
    assert_temporal_isolation(sp, "ts")
    assert sp["train"]["ts"].max() < sp["val"]["ts"].min() < sp["test"]["ts"].min()
    assert len(sp["train"]) + len(sp["val"]) + len(sp["test"]) < 30   # purge gap rows dropped


def test_session_straddling_boundary_is_dropped_not_split():
    t = pd.to_datetime(["2022-01-10 23:00", "2022-01-11 01:00", "2022-01-05 00:00"], utc=True)
    df = pd.DataFrame({"ts": t, "session_id": ["A", "A", "B"]})
    sp = chronological_split(df, "ts", train_end="2022-01-10T23:59:59Z",
                             val_end="2022-01-20T23:59:59Z", group_col="session_id")
    got = {k: set(v["session_id"]) for k, v in sp.items()}
    assert got["train"] == {"B"} and not (got["val"] | got["test"]) & {"A"}


def test_isolation_check_catches_overlap():
    d = _df()
    with pytest.raises(LeakageError):
        assert_temporal_isolation({"train": d.iloc[10:20], "val": d.iloc[0:5], "test": d.iloc[20:]}, "ts")


def test_future_feature_checks():
    with pytest.raises(LeakageError):
        assert_no_future_named_features(["hour", "next_day_weather"])
    t = pd.Series(pd.to_datetime(["2022-01-01", "2022-01-02"], utc=True))
    with pytest.raises(LeakageError):
        assert_features_not_after_target(t + pd.Timedelta(days=1), t)
    assert_features_not_after_target(t - pd.Timedelta(days=1), t)


def test_asof_join_never_uses_future_record():
    left = pd.DataFrame({"ts": pd.to_datetime(["2022-01-02 12:00"], utc=True)})
    right = pd.DataFrame({"ts": pd.to_datetime(["2022-01-02 00:00", "2022-01-03 00:00"], utc=True),
                          "wx": [1.0, 99.0]})
    assert asof_join_no_future(left, right, on="ts")["wx"].iloc[0] == 1.0


def test_baseline_uses_training_data_only():
    tr = pd.DataFrame({"ts": pd.date_range("2022-01-03", periods=24, freq="h", tz="UTC"), "y": 1.0})
    m = TimeOfWeekBaseline("UTC").fit(tr["ts"], tr["y"])
    unseen = pd.Series(pd.date_range("2022-01-05", periods=3, freq="h", tz="UTC"))  # new weekday
    assert (m.predict(unseen) == 1.0).all()            # falls back to train mean, no test info


def _snaps():
    return pd.DataFrame({"station_id": ["a", "b"], "snapshot_date": ["2021-06-01"] * 2})


def test_asof_inventory_requires_snapshot_not_later_one():
    with pytest.raises(NoSnapshotAvailable):
        reconstruct_inventory_asof(_snaps(), None, pd.Timestamp("2020-06-01"))


def test_asof_inventory_excludes_events_not_yet_known():
    ev = pd.DataFrame({
        "station_id": ["c", "d", "a"], "event_type": ["opened", "opened", "closed"],
        "event_date": ["2021-07-01", "2021-07-02", "2021-07-03"],
        "known_at_utc": ["2021-07-01T12:00:00Z", "2022-01-01T00:00:00Z", None]})
    inv, rep = reconstruct_inventory_asof(_snaps(), ev, pd.Timestamp("2021-08-01"))
    assert set(inv["station_id"]) == {"a", "b", "c"}   # d learned later; a's closure has no known_at
    assert rep["events_excluded_not_yet_known"] == 1 and rep["events_excluded_unknown_known_at"] == 1
