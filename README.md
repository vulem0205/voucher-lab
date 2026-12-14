# Voucher Lab · Who should get the next voucher?

**Product data science** · Uplift modeling, policy evaluation and experiment design

[Tiếng Việt](docs/DECISION.vi.md) · [Methods and results](docs/METHODS.md) · [Data card](docs/DATA_AUDIT_REPORT.md) · [Run locally](docs/REPRODUCE.md) · [Research figures](docs/FIGURES.md)

**Recommendation — keep the response ranking as the benchmark and test the switch on a new campaign.** With 25,435 slots, switching to predicted uplift would move 8,852 of them. The observed difference was **+4.75 binary responses per 10,000 eligible rows**. The descriptive 95% interval **[−5.78, +14.81]** includes both a loss and a gain. This result establishes neither superiority nor equivalence.

[![At 20% capacity, six adjusted intervals include zero against response ranking. Against random allocation, all six lie above zero.](docs/benchmark.svg)](docs/METHODS.md)

The chart shows six sensitivity analyses on the same final sample. The headline estimate comes from the unadjusted counts below. A team starting with random allocation faces a different decision from one considering replacing an existing ranking.

## Why the two lists disagree

A team can see a high response rate even when an incentive adds little. Both rules use the same model for the treatment-flagged arm. **R** ranks by predicted response in that arm, `p1`. **U** subtracts predicted baseline response, `p0`, then ranks by the signed difference `p1 − p0`.

At the prespecified **20%** capacity, the rankings share 16,583 slots. Only the two groups below change selection status. Rates are calculated within each observed arm.

| Selected only by | Control | Treatment flag | Within-group gap |
| --- | ---: | ---: | ---: |
| Uplift U | 119 / 4,250 | 163 / 4,602 | +0.742 pp |
| Response R | 506 / 4,189 | 566 / 4,663 | +0.059 pp |

The R-only group had response rates above 12% in **both** arms. Its higher response rate alone cannot establish which group benefits more. The [SQLite audit](sql/voucher_audit.sql) recomputes the difference in gaps from the [original aggregate cells](docs/phase05/summary.json), then weights it by `8,852 / 127,177`. The same comparison is +68.31 per 10,000 **transferred slots**. The smaller headline number measures the change across the entire eligible sample.

## Try it in a minute

Download [the standalone HTML demo](docs/phase06/VoucherLab.html) and open the saved file in a browser. The Vietnamese interface runs offline with 20 cost and capacity scenarios. The four numbered presets keep the estimator fixed.

1. Start at **20%**. Switch to **So với ngẫu nhiên** to change only the comparator.
2. Choose **Áp lực chi phí 2%**. With one unit per additional response, the modeled net value of U versus no allocation moves from **+12.52** at 0.5% cost to **−17.48** at 2% per slot.
3. Choose **Mở rộng độ phủ 40%**. The cost resets to 0.5%. The net point estimate falls to **+11.54**, even with twice the slots. [Explore the assumptions and the proposed experiment](docs/METHODS.md).

<details>
<summary>Preview the offline dashboard</summary>

![Locked primary estimate, allocation overlap, six adjusted comparisons and cost sensitivity](docs/phase06/dashboard.png)

</details>

## Reproduce the main result

From the repository root, use Python 3.12 with JSON-enabled SQLite. These two checks need only the standard library and the included aggregates.

```shell
python -m policy.verify docs/phase05
python -m scripts.portfolio_audit
```

The first command checks the evaluation receipts and output identities. The second independently reconstructs four capacity comparisons in memory. At 20% expect `k=25435`, `shared=16583`, `swaps=8852` and `per_eligible=+4.754530`.

| Review question | Where to look |
| --- | --- |
| Could historical selection distort the scores? | [Data audit](docs/DATA_AUDIT_REPORT.md) · [Covariate diagnostics](eda/analyze.py) |
| Which decisions were fixed before evaluation? | [Original protocol, Vietnamese](docs/RESEARCH_DESIGN.md) · [Model specification](specs/004-uplift/plan.md) |
| How are the two policies compared? | [Model fitting](uplift/fit.py) · [Ranking and resampling](uplift/ranking.py) · [Policy metrics](policy/metrics.py) |
| How does the proof of concept work? | [API and Docker](docs/REPRODUCE.md) · [Service checks](scripts/check_service.py) · [Tests](tests) |

## Scope and attribution

Independent study by [@vulem0205](https://github.com/vulem0205) using the [public Lazada sample released with DESCN](https://github.com/kailiang-zhong/DESCN/tree/main/data/Lazada_dataset). The response is binary. Its business event, response window, exposure and redemption are unverified. Assignment and sampling details limit causal interpretation. All costs are hypothetical.

Full-test summaries were inspected before the protocol was fixed. After the split, the final outcomes were evaluated once. This edition supports checking saved results, inspecting the modeling code and running the aggregate application. It excludes original records, fitted models and the final evaluation entry point. See [sources, usage scope and AI assistance](docs/RESEARCH_LOG.md).
