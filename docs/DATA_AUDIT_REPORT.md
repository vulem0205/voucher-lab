# Data card · Public Lazada voucher sample

[Overview](../README.md) · [Research design](RESEARCH_DESIGN.md) · [Sources](RESEARCH_LOG.md)

## What one row means

The [DESCN authors](https://github.com/kailiang-zhong/DESCN/tree/main/data/Lazada_dataset) released a sample of a larger voucher study. One record represents an observation in this sample. Multiple observations may refer to the same person. The market, collection dates, sampling fractions, identifier semantics and follow-up window are unresolved.

| Field | Use | Boundary |
| --- | --- | --- |
| `data_id` | Record key for integrity and deterministic tie breaking | Excluded from model features and this release |
| `is_treat` | Binary arm flag Z | Initial assignment, delivery, exposure and redemption may differ |
| `label` | Binary response Y | No verified mapping to purchase, revenue or profit |
| `f0` … `f82` | 83 anonymized numeric fields | Dropped constant `f70` for modeling. Availability before assignment is unverified |

## Split and isolation

| Input | Rows | Purpose |
| --- | ---: | --- |
| Original historical training set | 926,669 | Observational targeting under a prior policy |
| Excluded historical rows | 9,807 | Exact match to a public test feature profile |
| Retained training set | 916,862 | Fit the two response models |
| Public test sample | 181,669 | Split by a hash of the 83 original feature fields |
| Validation V | 54,492 | Model checks and separate nuisance fits |
| Final F | 127,177 | One evaluation after the design, models and rankings were fixed |

The rows in this table are nested. The same feature profile stayed in the same test partition. There are 125,456 distinct feature profiles in F. This protects against exact-profile overlap without guaranteeing separation by person.

The [initial audit](audit_results.json) records source checksums, including the archive SHA-256 `a657288e9a54539008004b321fcf986737e94aeea8468b9d70b96f6a974e73db`. The archive and both CSVs matched the published MD5 values. The historical audit included full-test summaries **before** protocol approval. After the split, F features were used to freeze the order. The evaluation then read F arm flags and responses once. [Freeze](phase05/freeze.json) · [Opening receipt](phase05/opened.json) · [Completion receipt](phase05/completed.json)

## What changed between samples?

On [retained training and V](phase03/results.json), 64 of 82 nonconstant features had absolute standardized mean differences of at least 0.10 between historical arms. In V, none crossed that threshold. A logistic classifier predicting the treatment flag scored ROC-AUC 0.904 on a held-out historical fold versus 0.519 out of fold on V. Between training and V, 56 of 82 features crossed the same threshold.

These diagnostics explain why historical targeting scores should not be treated as known assignment probabilities on F. They can reveal selection and distribution shift. They cannot establish the randomization unit, compliance, pre-treatment timing, independence or how observations entered the published sample.

![Covariate imbalance in the historical arms, validation arms and source comparison](phase03/figures/balance.png)

**Use this evidence for retrospective comparisons of binary response.** A deployment decision would require a new, instrumented experiment. See the [model and experiment notes](METHODS.md) and [behavioral hypotheses in Vietnamese](BEHAVIORAL_HYPOTHESES.md).
