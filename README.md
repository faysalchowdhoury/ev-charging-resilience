# Observability-Aware Assessment of Public EV Charging Accessibility and Resilience Across the United States, 2020–2026

Reproducible research code. Target venues: *Transportation Research Part C*; *Applied Energy*.

## Status (2026-12-23)
**Completed on real public data:** reported-inventory observability (RQ1), potential accessibility (RQ2) and simulated redundancy analysis (RQ4), using the AFDC electric-station snapshot and Census 2020 tract population centers. Generated outputs: `reports/results_summary.md`, `paper/tables/`, `paper/figures/`, `paper/exhibit_notes/`.

**Not done, and why:** no verified source contains port-status time series or failed-attempt outcomes, so operational availability, service reliability, the empirical arm of RQ3/RQ4, and RQ5 model transfer were **not run** (`make train` fails by design until an observed panel exists). Travel is a straight-line proxy, not road time. See `reports/source_audit/go_no_go.md`.

**Caveats that govern every number:** accessibility is *potential, inventory-based*; the AFDC snapshot is dated 2026-12-23 (a few hours after the 2026-12-22 freeze) and is not a 2020 snapshot; AFDC status codes are inventory status, not uptime; simulated results are counterfactuals.

Repository contributor: Faysal Chowdhoury. Repository authorship does not determine scholarly authorship.

## How to read the headline results
- **Accessibility is distance-based and potential.** Reported shares are "within X km straight-line of an inventoried, reported-operating, public, unrestricted DC-fast station". They are not road travel times, not station functionality, and not successful charging. The 1.3 circuity and 40 km/h proxy only affect the proxy-minute columns.
- **No confidence interval on the national share.** The 50 states and DC are the full study area, not a sample. The national value is descriptive. State variation is shown as a distribution (`state_coverage_distribution.csv`). A between-state bootstrap is kept only as `supplementary_between_state_bootstrap.csv` with its interpretation note.
- **Inventory freshness is not quality.** Confirmation age measures the time since the last confirmation record. It is not accuracy, operator quality or reliability. Temporarily unavailable (status T) is a snapshot status, not an outage rate.
- **Random removal is a design-dependent baseline.** With independent removal probability p, losing all k reachable stations has probability p^k, and the simulation is checked against that. Localized removals (300 station-centered events per radius) are exploratory and are analysed per event, not by pooled bin. Travel burden (change in nearest distance) is reported beside the loss counts.
- **Station counts reconcile.** `station_funnel.csv` traces 92,482 snapshot rows to the 16,104 stations used for DC-fast coverage, with each exclusion counted.

## Licence and attribution notes
AFDC data were obtained through the NLR Developer Network, whose terms allow use for any purpose, bar implying endorsement by DOE or NLR, and give no warranty (see `reports/source_audit/licence_review.md`). This work is not endorsed or certified by DOE, NLR or the U.S. Census Bureau. Raw data are not redistributed.

## Manuscript (Scientific Reports format)
`paper/manuscript/main.tex` follows the Scientific Reports layout (Introduction, Methods, Results, Discussion, Conclusion; numeric citations). The target is judged on technical soundness, not novelty. Result tables and `results_frozen.json` come from `scripts/build_manuscript_tables.py`. Figures come from `scripts/render_figures.py`, `scripts/render_manuscript_figures.py`, `scripts/render_main_figures.py` and `scripts/render_state_map.py`; the map needs the Census 2020 20 m state boundary file in `data/raw/census_boundaries/` (`https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_state_20m.zip`). Build with `latexmk -pdf main.tex` in `paper/manuscript/`.

Road-distance validation (modeled evidence): `scripts/validate_road_distance.py` draws 1,500 tracts (500 per density class, probability proportional to population) and routes each to its eight nearest eligible stations through the public OSRM demo server; responses are cached under the ignored `data/interim/`. `scripts/summarize_road_validation.py` writes the class summary, a difference-estimator national estimate with bootstrap intervals, a ratio-adjusted sensitivity and a split-half test. `scripts/validate_road_distance.py --k 20 --per-class 60 --out road_validation_pairs_k20.csv` and `scripts/summarize_candidate_test.py` check whether eight candidates suffice. The estimates are sample-based, not a complete national road analysis. `scripts/compare_osm_inventory.py` cross-checks the registry against an OpenStreetMap extract (query in `data/raw/osm/query.overpassql`). `scripts/run_simulation_sensitivity.py` and `scripts/run_simulation_stability.py` run the simulation sensitivity analyses (simulated evidence).

Open items before submission: the contribution statement, AI-use disclosure and journal policy checks are the author's decisions. Reference checks: Hanig 2025, Yu 2025, Raman 2022 and Qiu 2024 were read in full (`reports/source_audit/literature_full_text_notes.md`); the other references were checked against Crossref and OpenAlex metadata and abstracts only.

## Scope and time
- Geography: United States, all 50 states and DC, where actual source coverage supports it. Alaska and Hawaii only with verified coverage. Territories are separate.
- Study period: 2020-01-01 to **2026-12-22 (administrative data freeze)**. **2026 is incomplete and right-censored.** It is not a seventh complete year.

## Research questions and estimands
| | Question | Estimand (computed only when evidence supports it) |
|---|---|---|
| RQ1 | How do status/outcome data availability and quality vary by state, operator, charging level, urban/rural? | Telemetry coverage and known-status time share by group (`harmonization/observability.py`) |
| RQ2 | How do traffic, density, connector compatibility and redundancy shape accessibility? | Potential (inventory) accessibility; status-adjusted accessibility only above a coverage floor |
| RQ3 | How do weather and county grid disruptions coincide with outcome changes or potential accessibility? | Association with observed outcomes **only where outcomes exist**; exposure is county-level |
| RQ4 | How much do alternatives reduce accessibility loss under disruption? | Documented-event loss (empirical) and simulated removal loss (separate tables) |
| RQ5 | Do models transfer across held-out states/regions/climate/urbanicity? | Held-out error vs transparent baselines, with calibrated intervals |

Hypotheses H1–H5 are open questions, not expected results. No test encodes a desired outcome.

## Evidence classes
Every canonical record carries one of: **observed** (direct measurement), **reported** (operator/agency statement), **inferred** (documented derivation), **modeled** (model output on real inputs), **simulated** (counterfactual), **missing**, **unknown**.

- Potential accessibility is `modeled` and labelled inventory-based. Status-adjusted accessibility exists only where observed status coverage passes the floor.
- Simulated outputs are `evidence_class="simulated"` and live under `data/simulated/`. `guards.write_table` refuses to write simulated or fixture rows to `data/interim`, `data/processed`, `paper/tables`, `paper/figures`.
- A missing session is not an outage; low utilization is not an outage; county outage exposure is not a charger outage; missing telemetry is not an unavailable charger. Unknown status is never recoded as up or down; a missing probe bin is never 0 mph.

## Sources and access constraints
Configured in `configs/datasets.yaml`. Verification status per source is in `reports/source_audit/source_feasibility.csv`: **AFDC current and Census 2020 tract files are verified**; AFDC history and EV WATTS were inspected at dictionary level only; the rest are unverified.

| Source | Access | Constraint |
|---|---|---|
| AFDC current / historical | public (API `DEMO_KEY` used for the snapshot; use your own `NREL_API_KEY` to reproduce) | A current snapshot is not a 2020 snapshot; status is reporting, not uptime; history limits unverified |
| DOE EV WATTS | public | Described as 2019–2022; not extended to 2023–2026 |
| Caltech ACN-Data | registration | Token via `ACN_API_TOKEN` env var only; not nationally representative |
| NPMRDS (RITIS) | **licensed** | Local drops only; never fetched automatically; NHS only |
| NOAA ISD | public | Preserve QC flags; nearest-station joins need diagnostics |
| EAGLE-I | public | County-level only; 2023–24 and 2026 continuity unverified |
| EIA-861 | public | Annual context only |
| FHWA HPMS | public | Universe vs sample; annual vintages |
| Census ACS / urban-rural | public | ACS 5-year is multi-year; 2020 urban/rural |

Credentials: environment variables or a git-ignored `.env` (see `.env.example`). Never in YAML.

## Data directories and Git policy
`data/raw`, `data/interim`, `data/processed`, `data/dry_run`, `data/simulated` are git-ignored. `data/samples/` holds **synthetic unit-test fixtures only** (`SYNTHETIC_*`, every row `is_synthetic_fixture=True`); they must never enter empirical analysis or publication tables. No git repository has been initialized here, and nothing has been committed.

## Exact commands
Requires Python ≥ 3.10.
To reproduce the real-data outputs (public downloads, no licensed data):
```
# 1. AFDC electric stations (US) -> data/raw/afdc_current/alt_fuel_stations_elec_us.csv
curl -L "https://developer.nlr.gov/api/alt-fuel-stations/v1.csv?api_key=$NREL_API_KEY&fuel_type=ELEC&country=US&status=all&access=all" -o data/raw/afdc_current/alt_fuel_stations_elec_us.csv
# 2. Census 2020 tract population centers and Gazetteer -> data/raw/census/
#    https://www2.census.gov/geo/docs/reference/cenpop2020/tract/CenPop2020_Mean_TR.txt
#    https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_tracts_national.zip  (unzip)
make validate-sources && make panel && make stress && make figures
```
A later AFDC download will differ from the 2026-12-23 snapshot used here (the live inventory changes); compare against `reports/run_manifests/inventory_afdc_current.json`.

```
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"        # Windows; use .venv/bin/python elsewhere
make lint            # ruff
make test            # pytest, fixtures only, no network
make validate-sources  # exits 2 if a required source is absent
make panel           # needs real AFDC file + verified column_map + OD table
make train | stress | figures
make dry-run         # fixture-only smoke run; writes only to data/dry_run/
```
Without GNU make, run the same commands from the `Makefile` directly, e.g. `python scripts/build_inventory.py --dry-run` with `PYTHONPATH=src`.

## Reproducing tests without external data
`python -m pytest` uses only in-code synthetic fixtures. No network access is used anywhere in this repository; the loaders read local files only.

## Known unverified assumptions
See `reports/source_audit/schema_assumptions.md`. Column maps are config-driven and verified only for AFDC current and the Census files. Connector compatibility is station-level, not port-level. Null AFDC level counts may mean "none" or "not reported". Routing is not bundled: real-data accessibility uses a straight-line proxy (circuity 1.3, 40 km/h), and the density classes are a proxy for, not the Census, urban/rural classification.

## Modeling policy
Descriptive statistics and intervals, time-of-week baselines, ridge/Poisson GLM, random forest and gradient boosting. All imputers/scalers live inside pipelines fit on training data. Intervals: cluster bootstrap by site/state; split conformal with a calibration set disjoint from test. No deep learning: `models/spatiotemporal.py` is a gate that refuses until data, baselines, rationale and holdouts exist, and the package does not import torch. No PINN framing.

## Stage 0 gate
**No-go for training; go for source verification.** See `reports/source_audit/go_no_go.md`.

## Figure 1 pipeline

`pipelines/ev_access_pipeline/` holds typed stage collectors (`stage_01_ingest` to `stage_06_counterfactuals`) and `stage_07_render_fig1`. Stages 01-06 read the result tables the analysis scripts already wrote, check them (for example record conservation in the funnel, simulated labels on every counterfactual row, a closed uptime gate without telemetry) and write manifests to `reports/pipeline/`. They do not recompute the results. Stage 07 draws `paper/figures/fig1_pipeline.{pdf,svg,png}` only from those manifests. Run `PYTHONPATH=src:. python -m pipelines.ev_access_pipeline.run_all`; `tests/test_fig1_pipeline.py` checks that every box number matches its manifest, that legend styles match the drawn classes, and that no arrow is diagonal or crosses a box.

## Clean-clone reproduction

`python scripts/reproduce_clean.py --workdir <empty dir>` clones the repository, installs it in a fresh virtual environment, copies the raw inputs from the working tree, extracts the archived OSRM responses (`reproducibility/osrm_cache_responses.tar.gz`, checksums in `reproducibility/osrm_cache_manifest.json`), reruns every analysis, table and Figure 1 step, and compares the outputs with the committed files. Routing is replayed from the archive, not re-queried; a fresh query to the public OSRM server may return different routes if its road data change.
