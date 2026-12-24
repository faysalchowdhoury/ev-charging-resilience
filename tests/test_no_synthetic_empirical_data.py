import pandas as pd
import pytest

from evresilience.config import repo_root
from evresilience.fixtures import make_site_hour_panel, make_stations, write_samples
from evresilience.guards import EMPIRICAL_DIRS, FixtureLeakError, has_fixture_rows, write_table


def test_fixture_frames_are_marked():
    for df in (make_stations(), make_site_hour_panel(n_sites=2, days=1)):
        assert has_fixture_rows(df) and df["is_synthetic_fixture"].all()
        assert df["source_name"].str.startswith("SYNTHETIC_FIXTURE").all()


@pytest.mark.parametrize("sub", ["data/processed/x.csv", "data/interim/x.csv",
                                 "paper/tables/x.csv", "paper/figures/x.csv"])
def test_fixture_rows_cannot_be_written_to_empirical_paths(sub):
    path = repo_root() / sub
    with pytest.raises(FixtureLeakError):
        write_table(make_stations().assign(connector_types="CCS"), path)
    assert not path.exists()


def test_unmarked_fixture_is_still_caught_by_source_name():
    df = make_stations().drop(columns=["is_synthetic_fixture"])
    assert has_fixture_rows(df)


def test_dry_run_path_is_not_empirical(tmp_path):
    p = write_table(make_stations().assign(connector_types="CCS"),
                    repo_root() / "data" / "dry_run" / "_t.csv")
    assert p.exists()
    p.unlink()


def test_samples_directory_is_all_synthetic():
    write_samples()
    d = repo_root() / "data" / "samples"
    csvs = list(d.glob("*.csv"))
    assert csvs and all(p.name.startswith("SYNTHETIC_") for p in csvs)
    for p in csvs:
        df = pd.read_csv(p)
        assert df["is_synthetic_fixture"].all()
        assert df["source_name"].str.startswith("SYNTHETIC_FIXTURE").all()


def test_no_fixture_rows_in_existing_empirical_outputs():
    root = repo_root()
    for d in EMPIRICAL_DIRS:
        for f in (root / d).rglob("*.csv") if (root / d).exists() else []:
            df = pd.read_csv(f)
            assert not has_fixture_rows(df), f"fixture rows found in {f}"
