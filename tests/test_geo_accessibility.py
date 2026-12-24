import numpy as np
import pytest

from evresilience.fixtures import make_od, make_origins, make_stations
from evresilience.metrics.accessibility import geo_accessibility, potential_accessibility

KW = dict(radius_km=25.0, beta=0.1, circuity=1.3, speed_kmh=40.0)


def _setup():
    st = make_stations()
    o = make_origins(st)
    return st, o


def test_geo_matches_reference_implementation_on_fixtures():
    st, o = _setup()
    g = geo_accessibility(o.rename(columns={"origin_id": "origin_id"}), st, thresholds_km=(10.0, 25.0), **KW)
    od = make_od(st, o)   # same proxy rule: 1.3 circuity, 40 km/h
    ref = potential_accessibility(od, st, o["origin_id"].tolist(),
                                  max_minutes=25.0 * 1.3 / 40.0 * 60.0, beta=0.1)
    m = g.merge(ref, on="origin_id")
    assert np.allclose(m["decay_sum_x"], m["decay_sum_y"], rtol=1e-6)
    assert (m["n_within_25km"] == m["n_within"]).all()


def test_geo_monotone_when_station_added_and_nearest_never_zero_when_none():
    st, o = _setup()
    base = geo_accessibility(o, st.iloc[:4], thresholds_km=(10.0,), **KW)
    more = geo_accessibility(o, st.iloc[:8], thresholds_km=(10.0,), **KW)
    assert (more["decay_sum"] >= base["decay_sum"] - 1e-12).all()
    assert (more["n_within_10km"] >= base["n_within_10km"]).all()
    assert (more["nearest_km"] <= base["nearest_km"] + 1e-12).all()
    none = geo_accessibility(o, st.iloc[0:0], thresholds_km=(10.0,), **KW)
    assert none["nearest_km"].isna().all() and (none["decay_sum"] == 0).all()


def test_geo_refuses_missing_ports_or_coordinates():
    st, o = _setup()
    with pytest.raises(ValueError):
        geo_accessibility(o, st.assign(n_ports=np.nan), **KW)


def test_geo_labels_proxy_basis():
    st, o = _setup()
    g = geo_accessibility(o, st, **KW)
    assert (g["travel_time_basis"] == "euclidean_proxy").all() and (g["evidence_class"] == "modeled").all()
