# Transportation Research Part C benchmark (measured, not assumed)

Sample: 14 TR-C articles (2024-2026 publication years) with open full text on arXiv, parsed with
pdftotext on 2026-12-24, plus reference counts for 40 TR-C research articles published
2026-11-07 to 2026-12-22 from the OpenAlex works API (`referenced_works_count`).
Caveats: arXiv versions are preprints, not the Elsevier versions; heading detection is heuristic;
word totals include captions, table text and appendices. Treat all values as approximate.

| Measure | Result |
|---|---|
| Reference count, OpenAlex, 40 papers | range 29-87, median about 52 |
| Reference count, parsed lists, 11 papers | range 34-92 |
| Body words, 14 papers | range 7,825-19,981; median about 12,700 |
| Figures per paper, 14 papers | range 6-20; median 13.5 |
| Tables per paper, 14 papers (heuristic) | range 0-11; median about 4 |
| Core structure | Introduction; Literature review; Methodology; Experiments or Results; (Discussion); Conclusion |
| Approx. word share | intro 10%, literature 11%, methodology 28%, experiments/results 30%, discussion 8%, conclusion 6% |
| Profile (scholar-studio, 7 full texts) | abstract median 226 words; keywords median 9; author-year citations |

Fit caveat: most sampled papers propose a new model, algorithm or control method and evaluate it
against baselines. This study is a descriptive national data analysis. Format and length can be
matched; the methodological-novelty expectation cannot be met by formatting.
