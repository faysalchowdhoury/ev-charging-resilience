# Results summary (generated from result tables; do not edit by hand)

Data: AFDC electric-station snapshot (reported inventory, retrieved 2026-12-23) and Census 2020 tract population centers. Accessibility is **distance-based potential accessibility** (straight-line, inventory only: no road network, congestion, or operational status). Counterfactual results are **simulated**.

Scope: this file summarizes the straight-line national analysis, observability and the first simulations. The road validation, OSM cross-check, simulation sensitivity and Figure 1 manifests are in `paper/tables` and `reports/pipeline`; the manuscript tables are the reference for those.

## 1. National distance-based potential accessibility (descriptive; no interval)

The 50 states and DC are the complete study area, so the national figures are population-weighted descriptive statistics, not sample estimates.

| Scenario | Within 10 km | Within 25 km | State range at 25 km (min–median–max) |
|---|---|---|---|
| dc_any | 83.8% (277,749,910 of 331,449,281) | 95.5% | 68.9% (MT) – 94.7% – 100.0% (CT) |
| dc_ccs | 81.9% (271,389,299 of 331,449,281) | 94.7% | 65.8% (MT) – 93.7% – 100.0% (CT) |
| dc_nacs | 73.4% (243,441,829 of 331,449,281) | 89.9% | 54.8% (AR) – 87.2% – 100.0% (DC) |
| l2plus | 89.8% (297,746,097 of 331,449,281) | 97.9% | 76.4% (ND) – 98.5% – 100.0% (CT) |

A between-state bootstrap is kept only as a supplementary analysis (`supplementary_between_state_bootstrap.csv`): it assumes a hypothetical state superpopulation and is not a sampling confidence interval.

### Density-proxy gap (DC fast, any connector; NOT the Census urban/rural classification)

| Density class | Population | Within 10 km | Within 25 km |
|---|---|---|---|
| dense | 219,307,008 | 97.6% | 99.5% |
| intermediate | 71,238,492 | 73.9% | 95.2% |
| sparse | 40,903,781 | 27.2% | 74.5% |

Lowest states within 25 km (DC fast): MT 68.9%, ND 69.4%, AR 70.6%, MS 73.6%, SD 74.1%

Highest: RI 99.9%, NJ 100.0%, DC 100.0%, CT 100.0%, DE 100.0%

### Station funnel (how each scenario's stations are derived from the raw file)

| Scenario | Step | Stations | Removed at step |
|---|---|---|---|
| dc_any | all AFDC electric rows | 92,482 | 0 |
| dc_any | in 50 states + DC (territories removed) | 92,455 | 27 |
| dc_any | scenario class: public DC fast, any connector (all statuses, all access) | 17,100 | 75,355 |
| dc_any | reported status E (T and P removed) | 16,514 | 586 |
| dc_any | public and unrestricted (private, patron-only, unknown removed) | 16,104 | 410 |
| dc_any | has coordinates | 16,104 | 0 |
| dc_ccs | all AFDC electric rows | 92,482 | 0 |
| dc_ccs | in 50 states + DC (territories removed) | 92,455 | 27 |
| dc_ccs | scenario class: public DC fast with CCS (J1772COMBO) (all statuses, all access) | 13,823 | 78,632 |
| dc_ccs | reported status E (T and P removed) | 13,245 | 578 |
| dc_ccs | public and unrestricted (private, patron-only, unknown removed) | 12,864 | 381 |
| dc_ccs | has coordinates | 12,864 | 0 |
| dc_nacs | all AFDC electric rows | 92,482 | 0 |
| dc_nacs | in 50 states + DC (territories removed) | 92,455 | 27 |
| dc_nacs | scenario class: public DC fast with NACS (TESLA/J3400) (all statuses, all access) | 5,686 | 86,769 |
| dc_nacs | reported status E (T and P removed) | 5,636 | 50 |
| dc_nacs | public and unrestricted (private, patron-only, unknown removed) | 5,627 | 9 |
| dc_nacs | has coordinates | 5,627 | 0 |
| l2plus | all AFDC electric rows | 92,482 | 0 |
| l2plus | in 50 states + DC (territories removed) | 92,455 | 27 |
| l2plus | scenario class: public Level 2 or DC fast, any connector (all statuses, all access) | 91,964 | 491 |
| l2plus | reported status E (T and P removed) | 90,191 | 1,773 |
| l2plus | public and unrestricted (private, patron-only, unknown removed) | 83,176 | 7,015 |
| l2plus | has coordinates | 83,176 | 0 |

### Sensitivity (DC fast, any connector)

| Variant | Threshold | Stations | Population covered |
|---|---|---|---|
| baseline_E_only | 10 km | 16,104 | 83.8% |
| baseline_E_only | 25 km | 16,104 | 95.5% |
| include_temporarily_unavailable | 10 km | 16,589 | 84.1% |
| include_temporarily_unavailable | 25 km | 16,589 | 95.7% |
| exclude_approximate_geocode | 10 km | 16,101 | 83.8% |
| exclude_approximate_geocode | 25 km | 16,101 | 95.5% |

## 2. Observability of the REPORTED inventory (not operations)

AFDC has no port-status time series, so uptime and service reliability are not computable from it. 'Not confirmed >365 d' is the age of the last confirmation record. It is **not** data accuracy, operator quality or reliability, and the confirmation process for automated feeds is unverified. 'Status T' is a snapshot share of stations reported temporarily unavailable, not a historical outage rate.

| Network (≥500 stations) | Stations | Status T (snapshot) | Not confirmed >365 d | Median days since confirmed |
|---|---|---|---|---|
| ChargePoint Network | 50,419 | 0.7% | 0.4% | 0 |
| Non-Networked | 8,726 | 2.2% | 43.0% | 344 |
| OTHER (outside top 15) | 7,788 | 3.3% | 16.3% | 1 |
| Blink Network | 6,169 | 4.8% | 0.3% | 0 |
| Tesla Destination | 4,533 | 0.0% | 13.0% | 118 |
| Tesla | 3,388 | 0.0% | 0.0% | 188 |
| EV Connect | 1,592 | 13.9% | 5.6% | 0 |
| AMPUP | 1,480 | 0.0% | 1.1% | 71 |
| FLO | 1,261 | 1.9% | 0.1% | 0 |
| Electrify America | 1,253 | 0.1% | 0.0% | 0 |
| LOOP | 1,233 | 0.0% | 0.0% | 71 |
| RED_E | 1,191 | 3.4% | 0.3% | 1 |
| eVgo Network | 1,177 | 3.8% | 0.0% | 1 |
| VIALYNK | 1,062 | 9.2% | 0.0% | 1 |
| SWTCH | 646 | 0.2% | 28.5% | 344 |
| OpConnect | 537 | 1.5% | 0.0% | 0 |

| Charging class | Stations | Status T (snapshot) | Not confirmed >365 d |
|---|---|---|---|
| l2 | 74,864 | 1.4% | 7.1% |
| dc_fast | 17,100 | 2.9% | 3.9% |
| l1 | 486 | 0.2% | 24.9% |
| unknown | 5 | 20.0% | 100.0% |

## 3. SIMULATED disruption (counterfactual; not observed outages)

### 3a. Random 10% removal is a design-dependent baseline

With independent removal at probability p, a tract with k reachable stations loses all of them with probability p^k. Observed results sit on that analytic expectation, so they are not an empirical finding about network resilience.

| Baseline stations within 25 km | Population | Observed share losing all reach | Analytic p^k expectation |
|---|---|---|---|
| 1 | 53,250,435 | 10.7% | 10.0% |
| 2-4 | 151,487,725 | 0.5% | 0.4% |
| 5-9 | 175,982,875 | 0.0% | 0.0% |
| 10-19 | 247,507,425 | 0.0% | 0.0% |
| 20+ | 954,397,955 | 0.0% | 0.0% |

### 3b. Localized removal, EXPLORATORY: distribution across disruption events

Each event removes every DC fast station within the stated radius of a randomly drawn station. The unit of analysis is the event; pooled redundancy bins are dominated by a few events and are not interpreted. Population = people in tracts that had baseline reach and lie within the event's footprint.

| Scenario | Metric | Events | Median | P25 | P75 | P90 | Max |
|---|---|---|---|---|---|---|---|
| localized_removal_r10km | share_pop_losing_all_reach | 300 | 0.0% | 0.0% | 0.5% | 37.3% | 100.0% |
| localized_removal_r10km | mean_delta_nearest_km | 300 | 0.9 km | 0.5 km | 3.3 km | 12.1 km | 139.2 km |
| localized_removal_r10km | share_pop_delta_gt_10km | 300 | 1.3% | 0.0% | 16.5% | 56.5% | 100.0% |
| localized_removal_r25km | share_pop_losing_all_reach | 300 | 3.3% | 0.4% | 17.8% | 57.9% | 100.0% |
| localized_removal_r25km | mean_delta_nearest_km | 300 | 5.0 km | 2.8 km | 8.3 km | 18.9 km | 139.2 km |
| localized_removal_r25km | share_pop_delta_gt_10km | 300 | 21.2% | 12.0% | 39.5% | 65.3% | 100.0% |
| localized_removal_r5km | share_pop_losing_all_reach | 300 | 0.0% | 0.0% | 0.0% | 13.1% | 100.0% |
| localized_removal_r5km | mean_delta_nearest_km | 300 | 0.3 km | 0.1 km | 1.3 km | 6.8 km | 139.2 km |
| localized_removal_r5km | share_pop_delta_gt_10km | 300 | 0.0% | 0.0% | 0.0% | 35.4% | 100.0% |
| station_removal | share_pop_losing_all_reach | 5 | 0.4% | 0.4% | 0.4% | 0.5% | 0.5% |
| station_removal | mean_delta_nearest_km | 5 | 0.3 km | 0.3 km | 0.3 km | 0.3 km | 0.3 km |
| station_removal | share_pop_delta_gt_10km | 5 | 0.5% | 0.5% | 0.6% | 0.6% | 0.6% |

### 3c. Travel burden: change in distance to the nearest remaining DC fast station

Computed over tracts that had baseline reach. Δ = nearest distance after minus before (straight-line km).

| Scenario | Baseline stations within 25 km | Population | Lose all reach | Mean Δ (km) | P90 Δ (km) | Δ > 10 km |
|---|---|---|---|---|---|---|
| localized_removal_r10km | 1 | 655,130 | 24.1% | 5.35 | 20.20 | 16.0% |
| localized_removal_r10km | 2-4 | 3,954,789 | 21.9% | 7.87 | 26.85 | 24.0% |
| localized_removal_r10km | 5-9 | 8,162,623 | 13.3% | 6.23 | 21.76 | 26.6% |
| localized_removal_r10km | 10-19 | 18,613,684 | 1.9% | 2.80 | 10.31 | 10.4% |
| localized_removal_r10km | 20+ | 524,286,179 | 0.0% | 0.60 | 2.17 | 0.5% |
| localized_removal_r25km | 1 | 1,760,430 | 17.4% | 3.45 | 12.57 | 10.8% |
| localized_removal_r25km | 2-4 | 8,808,019 | 19.6% | 6.15 | 24.92 | 18.4% |
| localized_removal_r25km | 5-9 | 14,911,903 | 23.0% | 8.54 | 29.26 | 27.6% |
| localized_removal_r25km | 10-19 | 34,557,599 | 11.0% | 5.27 | 21.83 | 20.4% |
| localized_removal_r25km | 20+ | 773,873,123 | 1.3% | 4.46 | 15.71 | 20.8% |
| localized_removal_r5km | 1 | 337,382 | 33.3% | 9.12 | 36.86 | 26.9% |
| localized_removal_r5km | 2-4 | 2,843,549 | 20.1% | 7.68 | 26.85 | 20.4% |
| localized_removal_r5km | 5-9 | 6,446,855 | 4.7% | 3.22 | 10.12 | 10.1% |
| localized_removal_r5km | 10-19 | 14,241,082 | 0.2% | 1.00 | 3.85 | 2.3% |
| localized_removal_r5km | 20+ | 435,151,646 | 0.0% | 0.13 | 0.00 | 0.0% |
| station_removal | 1 | 53,250,435 | 10.7% | 2.66 | 3.35 | 8.1% |
| station_removal | 2-4 | 151,487,725 | 0.5% | 0.51 | 0.00 | 1.6% |
| station_removal | 5-9 | 175,982,875 | 0.0% | 0.25 | 0.00 | 0.5% |
| station_removal | 10-19 | 247,507,425 | 0.0% | 0.19 | 0.00 | 0.2% |
| station_removal | 20+ | 954,397,955 | 0.0% | 0.11 | 0.00 | 0.0% |
