import numpy as np
import pandas as pd
import pytest

from evresilience.ingestion.base import SchemaNotVerifiedError
from evresilience.ingestion.npmrds_loader import NpmrdsLoader
from evresilience.provenance import build_file_manifest, manifest_digest, sha256_file


def _manifest(p, **kw):
    return build_file_manifest(p, source_key="k", source_name="n", source_release="r",
                               access="public", license_note="l", origin="local", **kw)


def test_sha256_known_value(tmp_path):
    f = tmp_path / "a.txt"
    f.write_bytes(b"abc")
    assert sha256_file(f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_manifest_digest_reproducible_and_content_sensitive(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("x\n1\n")
    m1, m2 = _manifest(f), _manifest(f)
    m1["generated_at_utc"], m2["generated_at_utc"] = "t1", "t2"   # volatile field ignored
    assert manifest_digest(m1) == manifest_digest(m2)
    f.write_text("x\n2\n")
    assert _manifest(f)["digest"] != m1["digest"]


def test_manifest_records_rows_missingness_and_time_span(tmp_path):
    f = tmp_path / "a.csv"
    df = pd.DataFrame({"t": ["2022-01-01T00:00:00Z", "2022-01-02T00:00:00Z"], "v": [1.0, np.nan]})
    df.to_csv(f, index=False)
    m = _manifest(f, df=df, time_col="t")
    assert m["row_count"] == 2 and m["missingness"]["v"] == 0.5
    assert m["observed_min_timestamp"].startswith("2022-01-01")
    assert m["observed_max_timestamp"].startswith("2022-01-02")


def test_unspecified_fields_are_labelled_not_guessed(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("x\n1\n")
    m = build_file_manifest(f, source_key="k", source_name="n", source_release=None,
                            access="public", license_note=None, origin="local")
    assert m["source_release"] == "UNSPECIFIED" and m["schema_or_dictionary_version"] == "UNVERIFIED"


def test_loader_refuses_unverified_schema():
    raw = pd.DataFrame({"a": ["1"]})
    with pytest.raises(SchemaNotVerifiedError):
        NpmrdsLoader(column_map={"tmc_id": "a"}, schema_verified=False).to_canonical(raw)


def test_loader_refuses_incomplete_or_wrong_mapping():
    raw = pd.DataFrame({"a": ["1"], "b": ["2"], "c": ["3"]})
    with pytest.raises(SchemaNotVerifiedError):
        NpmrdsLoader(column_map={"tmc_id": "a"}, schema_verified=True).to_canonical(raw)
    with pytest.raises(KeyError):
        NpmrdsLoader(column_map={"tmc_id": "a", "measurement_time": "b", "speed": "zzz"},
                     schema_verified=True).to_canonical(raw)


def test_npmrds_missing_probe_stays_missing_not_zero():
    raw = pd.DataFrame({"id": ["t1", "t1"], "ts": ["x", "y"], "sp": ["55", ""]})
    out = NpmrdsLoader(column_map={"tmc_id": "id", "measurement_time": "ts", "speed": "sp"},
                       schema_verified=True).to_canonical(raw)
    assert out["speed"].iloc[0] == 55.0
    assert np.isnan(out["speed"].iloc[1]) and bool(out["probe_missing"].iloc[1])
    assert not (out["speed"] == 0).any()
