# Schema assumptions and verification log

Updated 2026-12-23 after Phase 1 verification of the AFDC current and Census sources.

## Verified (inspected directly)

| Source | What was inspected | Result |
|---|---|---|
| AFDC current | Official field dictionary page and the header of the downloaded CSV (92,482 rows, 76 columns) | Display-style headers (e.g. `EV DC Fast Count`, `EV Connector Types`, `ID`); codes `E/P/T` for status, `public/private` for access, `GPS/200-x` geocode ratings. The column map in `configs/datasets.yaml` uses these exact headers. |
| Census CenPop2020 tract file | Header and rows | `STATEFP,COUNTYFP,TRACTCE,POPULATION,LATITUDE,LONGITUDE`; 85,395 data rows. Code asserts the exact header and fails on mismatch. |
| Census 2020 Gazetteer (tracts) | Header and rows | `USPS,GEOID,ALAND,AWATER,ALAND_SQMI,AWATER_SQMI,INTPTLAT,INTPTLONG`; asserted in code. |
| AFDC historical dictionary | Dictionary page only | Adds `historical_change_at` and `historical_published`. No history file was downloaded. |
| EV WATTS | Dictionary PDF only | Sessions and EVSE tables; no coordinates, no status, no outcomes. No data file was downloaded. |

## Derivation rules applied to AFDC (all in `ingestion/afdc_loader.py`, tested)

- `n_ports` = sum of reported level 1, level 2 and DC fast counts; NaN if none reported. **Unverified:** whether a null level count means "none" or "not reported" (the dictionary does not say). `n_ports` may therefore be a lower bound.
- `public_access` is True only when `Access Code = public` and `Restricted Access = false`; patron-only is False; unknown stays NA and is excluded from accessibility.
- `charging_class`: `dc_fast` if DC count > 0, else `l2`, else `l1`, else `unknown`.
- `operating_reported` = status code `E`. `T` (temporarily unavailable) and `P` (planned) are excluded from the baseline accessibility inventory; including `T` is a sensitivity variant.
- Connector compatibility is **station-level**, from the connector list, not port-level. A DC fast station is counted as CCS-compatible if it lists `J1772COMBO`, and NACS-compatible if it lists `TESLA` (which the dictionary describes as NACS J3400 AC/DC). Whether every DC port at such a station carries that connector is unknown.
- PR and other territories carry `in_scope_50_states_dc = False` and are excluded from national analysis.

## Still unverified

- AFDC `Date Last Confirmed` semantics for automated feeds (e.g., many ChargePoint stations show 0 days). It is reported as given, as staleness of the *record*, not of the hardware.
- AFDC historical coverage and query limits.
- All sources listed as NOT_VERIFIED in `source_feasibility.csv` (ACN, NPMRDS, NOAA ISD, EAGLE-I data, EIA-861, HPMS).
- Licence/terms of every source were not read.

## Design assumptions (choices, not facts)

- Travel is a straight-line proxy: minutes = km × 1.3 / 40 km/h × 60. Coverage metrics use kilometres only and do not depend on these constants; the decay-weighted sum does.
- Density classes (sparse < 100, intermediate 100–1,000, dense ≥ 1,000 people per sq mi, from 2020 tract population and land area) are a proxy and not the Census 2020 urban/rural classification.
- Tract population centers represent where people are; within-tract distances are ignored.
- AFDC download used the public documented `DEMO_KEY` (rate-limited). For routine reproduction, use your own free key in the `NREL_API_KEY` environment variable; the key is never stored in this repository.
