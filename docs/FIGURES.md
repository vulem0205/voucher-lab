# Research figures

[Overview](../README.md) · [Technical interpretation](METHODS.md) · [Render the figures](REPRODUCE.md)

The thirteen original figures use Vietnamese labels. The English guide below identifies the question and sample for each. U ranks the predicted probability difference, R the predicted flagged-arm response. The additional [English comparison](benchmark.svg) uses the same final aggregates.

## Historical selection and validation

The [training and validation summaries](phase03/results.json) and [feature distributions](phase03/features.json) describe the data available during development. The [exploratory checks](phase03/exploration.json) consider correlated fields, repeats and how composition changes the apparent gap.

| Figure | What to inspect |
| --- | --- |
| [01 · Response gaps](phase03/figures/response.png) | How different are the historical and validation arm comparisons? |
| [02 · Balance](phase03/figures/balance.png) | Which comparisons show the strongest covariate imbalance? |
| [03 · Historical targeting](phase03/figures/historical.png) | How much can the prior selection process concentrate response? |
| [04 · Overlap](phase03/figures/overlap.png) | Are both arms represented across assignment scores? |

## Checking the rankings on V

[Validation results](phase04/validation.json) · [Profile resampling](phase04/profile.json) · [Row sensitivity](phase04/row.json)

| Figure | What to inspect |
| --- | --- |
| [05 · Calibration](phase04/figures/calibration.png) | Do predicted probabilities match observed rates by arm? |
| [06 · Transferred slots](phase04/figures/swaps.png) | Why can a favorable model prediction coexist with a negative observed difference? |
| [07 · Allocation](phase04/figures/allocation.png) | How do the rankings distribute the same number of slots? |
| [08 · Sensitivity](phase04/figures/sensitivity.png) | How dependent is the comparison on model choice and assumptions? |

## Final evaluation on F

[Saved estimates](phase05/summary.json) · [Capacity grid](phase05/curves.json) · [Cost scenarios](phase05/economics.json)

| Figure | What to inspect |
| --- | --- |
| [09 · Primary contrast](phase05/figures/contrast.png) | Does the comparison with R distinguish a loss from a gain? |
| [10 · Cumulative gain](phase05/figures/gain.png) | How do rankings compare with no allocation? |
| [11 · Qini](phase05/figures/qini.png) | How much estimated gain remains after subtracting random allocation? |
| [12 · Hypothetical economics](phase05/figures/economics.png) | When does slot cost change the sign of estimated net value? |
| [13 · Comparators](phase05/figures/comparators.png) | Does changing the benchmark change the decision? |
