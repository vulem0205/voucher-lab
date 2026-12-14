# How to evaluate a change in voucher targeting

[Overview](../README.md) · [Data card](DATA_AUDIT_REPORT.md) · [Run the checks](REPRODUCE.md) · [Original protocol in Vietnamese](RESEARCH_DESIGN.md)

## 1. Hold the number of slots fixed

A platform with one slot left can give it to the person with the highest predicted response under treatment, or to the person with the highest predicted change. If baseline demand differs, the rankings can disagree. The primary comparison fixes capacity at 20% of the final sample. Additional checks use 5%, 10% and 40%. They do not choose the budget.

For each row, two classifiers estimate the probability of response in each observed arm. R ranks by `p1` and U by `p1 − p0`. Both use exactly the same fitted `p1`. Each policy takes the top `floor(n × capacity)` rows, using a fixed hash to break ties. An individual score alone cannot decide who gets a slot.

## 2. Check the model before interpreting a ranking

The [T-learner](../uplift/fit.py) fits separate histogram gradient boosting classifiers to the 716,124 control and 200,738 flagged training rows. Trees allow nonlinear relationships without assigning meanings to anonymous fields. The cost of this flexibility is that subtracting two fitted probabilities can amplify calibration errors. A second T-learner with regularized logistic regressions tests sensitivity to model family. The primary specification stayed fixed.

| Validation V | Control | Treatment flag |
| --- | ---: | ---: |
| Observed response | 3.317% | 3.654% |
| Mean boosting prediction | 2.751% | 3.971% |
| Boosting ROC-AUC | 0.796 | 0.795 |
| Boosting log loss | 0.12670 | 0.13532 |
| Logistic log loss | 0.12769 | 0.13691 |

[Training specification](../specs/004-uplift/plan.md) · [Fitted model summaries](phase04/fit.json) · [Validation checks](phase04/check.json)

At 20% on V, the score-based comparison favored U by **+23.02** responses per 10,000 eligible rows. The observed comparison was **−9.32 [−25.58, +7.74]**. U maximizes the sum of its own score for the fixed slot count, so a nonnegative model-based advantage is guaranteed by construction. The observed gap has no such guarantee. This is why arm-level AUC and the predicted advantage cannot justify switching.

![Predicted and observed policy comparisons on the validation sample](phase04/figures/swaps.png)

## 3. Count only the changes, then scale to the whole sample

On the final sample F, let A contain the 8,852 rows only U selects, and B the 8,852 rows only R selects. The shared 16,583 slots cancel in an additive comparison. Let each gap be the flagged response rate minus the control rate, expressed as a fraction.

```text
gap A = 163 / 4,602 − 119 / 4,250
gap B = 566 / 4,663 − 506 / 4,189
D20   = 10,000 × (8,852 / 127,177) × (gap A − gap B)
      = +4.754530 responses per 10,000 eligible rows
```

The [paired bootstrap](../policy/metrics.py) resamples feature profiles and rebuilds both top-k lists on each common draw, holding fitted models fixed. The 2.5th and 97.5th percentiles of 2,000 draws give **[−5.78, +14.81]**. The interval is descriptive. The profile is a proxy for dependence. The procedure cannot account for unknown assignment clusters or uncertainty from model refitting.

An interpretation as the effect of changing allocation would require comparable arms within the relevant groups, pre-assignment features, support, consistent treatment, suitable sampling and no material interference. Actual exposure and redemption require separate measurements. [Data limitations](DATA_AUDIT_REPORT.md)

## 4. Change the comparator and stress the assumptions

IPW weights observed outcomes by inverse arm probabilities. AIPW, labeled DR, adds a separate outcome regression and weights the residuals. Under the identification and support assumptions, DR can tolerate an incorrect assignment model if the outcome regressions are correct, or vice versa. Unknown timing or selection into the sample can still invalidate a causal reading.

The assignment probability models use the overall flag rate, strata formed from `f43` and `f44`, or logistic regression on X. Nuisance fits use V and stay separate from the historical ranking models. The 20% campaign capacity is unrelated to the historical assignment probability.

| Method on F | U minus R | U minus random allocation |
| --- | ---: | ---: |
| IPW · pooled | +2.41 [−8.86, +12.50] | +14.45 [+2.81, +25.18] |
| IPW · strata | +5.72 [−5.53, +15.85] | +11.93 [+0.33, +22.72] |
| IPW · logistic | +4.40 [−6.87, +14.54] | +14.88 [+3.21, +25.82] |
| DR · pooled | +3.43 [−7.12, +13.24] | +14.62 [+3.29, +24.82] |
| DR · strata | +3.55 [−6.89, +13.30] | +14.57 [+3.16, +24.97] |
| DR · logistic | +3.31 [−7.23, +13.10] | +14.20 [+2.88, +24.50] |

All entries are per 10,000 eligible rows at 20% with descriptive 95% intervals. Random allocation means uniform selection of the same number of slots in expectation. The six clipped specifications duplicate the six shown in the [saved results](phase05/summary.json). These comparisons share one sample. They are not independent replications.

The [gain and Qini curves](FIGURES.md) also compare performance across capacities. Under pooled DR the paired U minus R area difference is +2.61 [−5.37, +10.37] across the full grid. An average over capacities cannot answer a question at a fixed budget.

## 5. Price the policy under explicit assumptions

For 10,000 eligible rows, net value equals the estimated gain over no allocation times the assumed value per additional response, less the number of allocated slots times the assumed cost per slot. With uniform costs, expenses cancel between U and R at equal capacity. They matter when comparing U with no allocation or expanding coverage.

| Pooled DR scenario | Gain over no allocation | Assumed spend | Net value and descriptive 95% interval |
| --- | ---: | ---: | ---: |
| 20% coverage, cost 0.005 | +22.52 | 10.00 | +12.52 [−1.13, +25.65] |
| 40% coverage, cost 0.005 | +31.54 | 20.00 | +11.54 [−3.28, +26.94] |
| 20% coverage, cost 0.020 | +22.52 | 40.00 | −17.48 [−31.13, −4.35] |

The [scenario grid](phase05/economics.json) sets one additional response to one unit. The extra 20 percentage points of coverage add about 9.02 estimated responses and cost 10 units. This is a point comparison without a separate paired interval for the expansion. It does not establish an optimum. Redemption-based costs, co-funding and margin could change the decision.

## 6. Test the switch in a new campaign

1. Define the eligibility snapshot, response event, observation window, assignment unit and minimum worthwhile net gain before seeing outcomes. Record delivery, exposure and redemption separately.
2. Keep common slots unchanged. If pairs are independent, match each U-only candidate to one R-only candidate and randomize which side gets one slot. Each assignment preserves capacity.
3. Compare the **sum of both members’ responses** across pairs assigned to U versus R. Counting recipients alone would drop the baseline responses of those left out. Scale the difference in pair means by pairs per eligible row and by 10,000.
4. Power the test using disagreement pairs, a prespecified effect threshold and the variance of pair totals. Estimate uncertainty at the randomization unit. Where merchant or household spillovers are material, assess cluster assignment before launch.
5. Require sufficient net benefit and acceptable complaint, opt-out, merchant displacement and longer-term response metrics. A separate holdout would be needed to compare against no allocation.

This experiment is a proposal. No live A/B test, verified customer impact or realized financial return is claimed.
