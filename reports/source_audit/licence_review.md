# Licence and terms review (2026-12-23)

What was read is the text actually returned by the fetched pages. This is not legal advice.

| Source | Page read | What it says | Open issues |
|---|---|---|---|
| AFDC station data via the NLR Developer Network API | https://developer.nlr.gov/terms/ | "These data and software code ('Data') are provided by the National Laboratory of the Rockies ... for the U.S. Department of Energy ... and may be used for any purpose whatsoever." The DOE/NLR/Alliance names may not be used to endorse or promote any entity that uses the Data. No support obligation. Data are provided "as is" with no warranty. The user agrees to indemnify DOE/NLR/Alliance against claims arising from the user's use and distribution of the Data. | Do not imply endorsement. Station records are contributed by networks; the terms page does not separately address third-party records. Raw data is kept out of the repository by policy, so redistribution of the data is not needed. |
| AFDC site | https://afdc.energy.gov/about (fetched) | Describes the AFDC as a DOE Transportation Technologies Office resource. No data licence text found on the page. | The AFDC download page itself carries no separate licence text in what was fetched. |
| Census 2020 tract population centers and Gazetteer (www2.census.gov static files) | directory listing page fetched | No licence statement found in what was fetched. | The Census API Terms of Service page (not used) requires a notice that the product "uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau" and bars attempts to identify respondents. The static files were not accessed through the API, so this notice is not clearly required, but adding a non-endorsement statement is low-cost and recommended. |
| EV WATTS, ACN, NPMRDS, NOAA ISD, EAGLE-I, EIA-861, HPMS | not read | unknown | NPMRDS requires an agreement and is never auto-fetched; ACN requires a token. |

## Decisions
- Add a non-endorsement and data-provenance statement to the README and manuscript.
- Do not commit raw data. Result tables derived from the data are small aggregates.
- Revisit before submission whether the journal requires a data-availability statement and whether any derived station-level table is shared.
