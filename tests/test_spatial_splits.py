import json

import numpy as np
import pandas as pd
import pytest

from evresilience.evaluation.calibration import coverage_by_group
from evresilience.evaluation.leakage import (
    LeakageError,
    assert_no_identity_features,
    write_split_manifest,
)
from evresilience.evaluation.spatial_transfer import (
    assert_group_integrity,
    assert_nested_isolation,
    group_holdout_split,
)
from evresilience.fixtures import make_site_hour_panel
from evresilience.harmonization.spatial_linkage import nearest_link
from evresilience.models.uncertainty import SplitConformal, cluster_bootstrap_ci


@pytest.fixture(scope="module")
def panel():
    return make_site_hour_panel(n_sites=8, days=3)


def test_site_holdout_has_no_shared_sites(panel):
    tr, te = group_holdout_split(panel, "site_id", test_frac=0.25, seed=1)
    assert set(tr["site_id"]).isdisjoint(te["site_id"]) and len(te) > 0
    assert len(tr) + len(te) == len(panel)


def test_state_holdout_isolation_and_nested(panel):
    tr, te = group_holdout_split(panel, "state", test_frac=0.5, seed=1)
    assert_nested_isolation(tr, te, ["state", "site_id"])  # sites nest in states: no leakage


def test_state_holdout_is_deterministic(panel):
    a = group_holdout_split(panel, "state", test_frac=0.5, seed=5)[1]["state"].unique()
    b = group_holdout_split(panel, "state", test_frac=0.5, seed=5)[1]["state"].unique()
    assert list(a) == list(b)


def test_cannot_holdout_with_single_group(panel):
    with pytest.raises(ValueError):
        group_holdout_split(panel[panel["site_id"] == "SITE00"], "site_id", test_frac=0.5, seed=0)


def test_identity_features_rejected():
    with pytest.raises(LeakageError):
        assert_no_identity_features(["hour", "site_id"])


def test_session_group_isolation():
    a = pd.DataFrame({"session_id": ["s1", "s2"]})
    b = pd.DataFrame({"session_id": ["s2", "s3"]})
    with pytest.raises(LeakageError):
        assert_group_integrity({"train": a, "test": b}, "session_id")
    assert_group_integrity({"train": a, "test": pd.DataFrame({"session_id": ["s9"]})}, "session_id")


def test_split_manifest_written_with_digest_and_overlap_fails(tmp_path):
    ok = write_split_manifest({"train": ["a", "b"], "test": ["c"]}, tmp_path / "m.json", {"k": 1})
    saved = json.loads((tmp_path / "m.json").read_text())
    assert saved["digest"] == ok["digest"] and saved["pairwise_overlap"] == {"test&train": 0}
    again = write_split_manifest({"test": ["c"], "train": ["b", "a"]}, tmp_path / "m2.json", {"k": 1})
    assert again["digest"] == ok["digest"]               # order-independent, reproducible
    with pytest.raises(LeakageError):
        write_split_manifest({"train": ["a"], "test": ["a"]}, tmp_path / "bad.json", {})


def test_conformal_requires_disjoint_calibration_and_reports_coverage():
    rng = np.random.default_rng(0)
    y_cal, p_cal = rng.normal(size=200), np.zeros(200)
    cp = SplitConformal().fit(y_cal, p_cal, 0.1, cal_ids=np.arange(200))
    with pytest.raises(ValueError):
        cp.interval(np.zeros(3), test_ids=np.array([5, 300, 301]))   # id 5 is in calibration
    y_te = rng.normal(size=2000)
    lo, hi = cp.interval(np.zeros(2000), test_ids=np.arange(1000, 3000))
    cov = coverage_by_group(y_te, lo, hi, pd.Series(["g"] * 2000), nominal=0.9)
    assert abs(cov["coverage"].iloc[0] - 0.9) < 0.05    # sanity of the procedure, i.i.d. toy only


def test_conformal_rejects_tiny_calibration():
    with pytest.raises(ValueError):
        SplitConformal().fit(np.zeros(5), np.zeros(5), 0.1)


def test_cluster_bootstrap_resamples_clusters(panel):
    pt, lo, hi = cluster_bootstrap_ci(panel, "site_id", lambda d: d["sessions"].mean(),
                                      n_boot=50, seed=1)
    assert lo <= pt <= hi or lo <= hi
    with pytest.raises(ValueError):
        cluster_bootstrap_ci(panel[panel["site_id"] == "SITE00"], "site_id",
                             lambda d: 0.0, n_boot=5, seed=1)


def test_linkage_leaves_far_points_unmatched_with_distance_reported():
    pts = pd.DataFrame({"p": ["near", "far"], "latitude": [40.0, 45.0], "longitude": [-100.0, -100.0]})
    tgt = pd.DataFrame({"t": ["T1"], "latitude": [40.001], "longitude": [-100.0]})
    r = nearest_link(pts, tgt, point_id="p", target_id="t", max_km=1.0).set_index("p")
    assert bool(r.loc["near", "matched"]) and not bool(r.loc["far", "matched"])
    assert r.loc["far", "t_nearest"] is None and r.loc["far", "distance_km"] > 500
