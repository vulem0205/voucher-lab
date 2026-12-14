# Phase 04 · Modeling specification before fit

2026-12-13 · [Gate 2 design](../../docs/RESEARCH_DESIGN.md) SHA-256 `262e45bc0d2b82272929ca63798aa7aeb4dc172918283a8a0f4f483b4de2c7cf`. Verified train and V against the [pinned inputs](../../docs/REPRODUCE.md). CPython 3.12.14, two threads, [locked environment](../../eda/requirements.txt). Pin scikit-learn 1.7.2 defaults for all unspecified options. Save effective parameters with artifacts.

## Fit boundary

- Only retained train. Numeric f0–f82 in that order except f70. No recoding, weights, calibration fit, early stopping or hyperparameter search. Train arms separately. Use their own response means for constant probability references.
- Primary HistGradientBoostingClassifier, log_loss, 100 iterations, learning_rate 0.05, max_leaf_nodes 15, min_samples_leaf 100, l2_regularization 1, early_stopping False, random_state 20261215. Compare U = p1 − p0 to R = p1 and secondary p0.
- Secondary logistic T, per-arm StandardScaler and LogisticRegression L2, C=1, intercept, newton-cholesky, max_iter 100, tol 1e-8. Compare its difference with its own p1 and with the primary rankings. No substitution.
- Internal checks only on held-out historical profile fold 0 (fold seed 20261217), fit on other folds. Inspect boosting stages 25/50/75/100 without changing 100. Refit main models on all retained train. For the historical selection diagnostic reuse Phase 03's full train Z regression specification.
- V-only refits of both primary arms excluding f43 and f44 together, then separately retaining train matches to V by raw 83-field equality. Read only the ZIP train member after checksum. Restore source order. Never reintroduce other quarantined profiles.

## Validation and constitution check

Save private models, scores, hashes, timing and reload verification separately from aggregate outputs. Resolve exact ties at descending top-k with SHA-256 then ID, seed 20261216, secondary 20261220. Primary 20%, secondary 5/10/40%. Compare to expected random, none and all. Generate paired contrasts with fixed scores, reranking each resampled batch. Use 2,000 whole-profile replicates (20261218) and 2,000 row replicates (20261219). No interval if any necessary cell fails. Cross-fit V working models as in Phase 03. Report clipped and raw IPW and DR, overlap and ESS. Inspect score calibration, swap groups, previous targeting, baseline risk, score quintiles and composition on V only. Defer final policy curves and economics to Phase 05. No F reads or inference upgrade.
