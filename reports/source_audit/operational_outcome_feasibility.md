# Operational-outcome feasibility

Updated 2026-12-23. Based on the sources actually inspected (see `source_feasibility.csv`).

| Quantity | Needed evidence | Finding | Feasible with inspected sources? |
|---|---|---|---|
| Operational availability (uptime) | Timestamped port-status observations + eligible-time denominator | AFDC gives a single station-level status code (E/P/T) per snapshot; no port-level status and no time series. EV WATTS dictionary shows no status fields. | **No.** National uptime is not claimable. |
| Charging service reliability | Observed successful and failed eligible attempts | No inspected source records attempts or failures. EV WATTS holds completed vehicle sessions only. | **No.** |
| Utilization | Sessions, energy, occupied time | EV WATTS (2019–2022, anonymized, 46% single-family residential EVSE, no coordinates) | Possible in principle, not a public-station census; not downloaded. |
| Inventory-based potential accessibility | Station inventory, connectors, access, population origins | AFDC current + Census 2020 tract centers | **Yes, done**, with a straight-line proxy. |
| Status-adjusted accessibility | Observed status over a known share of stations | Only the station-level reported code exists (E/T/P); T-inclusion is run as a sensitivity | Not computed as a distinct metric. |
| Empirical disruption/recovery | Observed outcomes during documented events | No outcome series identified; EAGLE-I would give county exposure only (not downloaded) | **No.** |
| Simulated disruption/recovery | Inventory + origins | Done: random and localized station removals, labelled simulated | **Yes, done.** |
| Observability of reported data (RQ1) | Inventory fields and their quality | Done: staleness of confirmation, temporarily-unavailable share, missing port counts, geocode precision, by state/network/charger class | **Yes, done** (this is observability of *reported inventory*, not of operations). |

## Consequence
H1 can be examined only as heterogeneity in reported-inventory quality. H3 and RQ5 have no observed outcome variable and were **not run**. H4 is addressed with simulation only, and its evidence is simulated, not observed.
