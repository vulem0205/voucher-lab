# Sources and scope

[Overview](../README.md) · [Data card](DATA_AUDIT_REPORT.md) · [Original study protocol](RESEARCH_DESIGN.md)

## Evidence from the publisher

| Source | What it supports | Reviewed |
| --- | --- | --- |
| Zhong et al., [DESCN, KDD 2022](https://arxiv.org/abs/2207.09920), [paper §4.1 and Table 1](https://arxiv.org/pdf/2207.09920) | Study setting and the authors’ account of the original training and test populations. The release is a smaller sample. | 13 Dec 2026 |
| [Data directory and checksums](https://github.com/kailiang-zhong/DESCN/tree/main/data/Lazada_dataset) | Public sample provenance, file structure and reference MD5 values | 14 Dec 2026 |
| [Author clarification](https://github.com/kailiang-zhong/DESCN/issues/5#issuecomment-2603791443) and [follow-up](https://github.com/kailiang-zhong/DESCN/issues/5#issuecomment-2608846615) | Historical selection and the reported experiment. The released sample lacks the detailed assignment protocol needed for this policy comparison. | 13 Dec 2026 |
| [Upstream terms](https://github.com/kailiang-zhong/DESCN/blob/main/data/Lazada_dataset/LICENSE) | Terms provided alongside the source sample | 14 Dec 2026 |

The authors' paper motivates the question. Voucher Lab fits separate arm models and compares rankings. It does not reproduce the DESCN neural network or report its performance as project results.

## What this edition contains

The released code, derived statistics, figures and demonstration are for inspection of this independent case study. No original archive, customer records, individual predictions, trained weights or executable final-evaluation entry point are distributed. Some fixed receipts contain relative input names and hashes for provenance. Those references do not provide access to the inputs.

Consult the upstream terms directly for any work with the source materials. This edition adds no open-source license or permission to redistribute the original data. There is no claim of affiliation with Lazada, the paper’s authors or any financial services provider.

## How the work was done

The project used AI assistance for implementation, tests, writing and review. The research choices and uncertainty limits are recorded in the [protocol](RESEARCH_DESIGN.md). The protocol's Gate 2 refers to internal approval of the comparison, split and analysis scope. It is preserved as a dated artifact. Results can be checked against [aggregate counts](phase05/summary.json) and a [separate SQL calculation](../sql/voucher_audit.sql). These checks are internal consistency checks. No new experiment or external audit is claimed.
