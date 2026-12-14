# Run Voucher Lab

[Overview](../README.md) · [Methods](METHODS.md) · [Screenshots and plots](FIGURES.md)

## Start without a dataset

Download [VoucherLab.html](phase06/VoucherLab.html). Open the saved file in a browser. No server, model, login or internet connection is required. On a code hosting page, use the file download control to get the HTML itself.

Run commands from the repository root. With CPython 3.12 and JSON-enabled SQLite, the standard library is sufficient for both checks.

```shell
python -m policy.verify docs/phase05
python -m scripts.portfolio_audit
```

The [verifier](../policy/verify.py) checks SHA-256 receipts, totals, curves, areas and scenario identities across 12 configurations. The [SQL audit](../sql/voucher_audit.sql) independently calculates the unadjusted contrasts from counts. Values are per 10,000 units of the stated denominator.

| Capacity | Slots | Shared | Transferred | Per 10,000 transferred slots | Per 10,000 eligible rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5% | 6,358 | 2,928 | 3,430 | +316.833506 | +8.545090 |
| 10% | 12,717 | 6,902 | 5,815 | +103.592962 | +4.736651 |
| 20% | 25,435 | 16,583 | 8,852 | +68.308497 | +4.754530 |
| 40% | 50,870 | 37,247 | 13,623 | +25.194702 | +2.698817 |

## What can be reproduced?

```mermaid
flowchart TB
  A["Frozen aggregate evidence"] --> B["Receipt and identity checks"]
  B --> C["Scenario calculations"]
  C --> D["Read-only FastAPI service"]
  C --> E["Offline HTML export"]
  A --> F["SQLite count audit"]
  A --> G["Research figures"]
```

This edition contains selected research code, aggregate outputs, the application and tests. The chart represents the runnable portion. [Training](../uplift/fit.py), [validation](../uplift/validate.py) and [policy evaluation](../policy/metrics.py) are available for code inspection and fixture tests. The original data, fitted models and one-time final evaluation procedure are excluded. Verifying stored results cannot reproduce a fit, rerun the original bootstrap, prove randomization or certify source data externally.

The [protocol](RESEARCH_DESIGN.md), [model plan](../specs/004-uplift/plan.md) and [receipts](phase05/freeze.json) retain historical identifiers. Some referenced research inputs are intentionally absent. Preserve exact JSON bytes and line endings when copying files. A hash mismatch warrants investigation.

## Python tests and rendering

The reference research environment uses CPython 3.12.14 on Windows. In a fresh Python virtual environment, run the following commands. The first installation option is for the reference Windows wheels. For other platforms, use `python -m pip install -r requirements.txt` instead of the first line. Cross-platform byte identity is unverified.

```shell
python -m pip install --only-binary=:all: --require-hashes -r requirements-win-py312.lock
python -m pip check
python -m unittest discover -s tests -v
```

This edition includes **86 Python tests**. Small synthetic fixtures test logic only. They are never used for empirical estimates. To render fresh copies, choose output paths that do not exist. The following example uses PowerShell 7.

```powershell
$out = Join-Path 'outputs' ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $out | Out-Null
python -m voucher.export "$out/VoucherLab.html"
python -m scripts.benchmark_chart "$out/benchmark.svg"
python -m eda.figures docs/phase03 "$out/03"
python -m uplift.figures docs/phase04 "$out/04"
python -m policy.figures docs/phase05 "$out/05"
```

## API and Docker

For a native server with the Python environment above, run `python -m uvicorn voucher.web:create_app --factory --host 127.0.0.1 --port 8765 --no-access-log`. Alternatively, from a local Linux Docker engine, build and run the container as follows.

```shell
docker build -t voucher-lab:local .
docker run --rm --read-only --cap-drop=ALL --security-opt=no-new-privileges -p 127.0.0.1:8765:8080 voucher-lab:local
```

Open [the local dashboard](http://127.0.0.1:8765/) after startup. Use Ctrl+C to stop it. The [Dockerfile](../Dockerfile) selects 19 application files, runs under UID 10001 and checks health. It requires no data mounts.

| Read-only GET route | Contract |
| --- | --- |
| [Health](http://127.0.0.1:8765/healthz) | Version, evidence receipt, mode and request counters |
| [Scenario](http://127.0.0.1:8765/api/v1/scenario?capacity=20&value=1&cost=0.005) | Capacity 5, 10, 20 or 40, response value 1e-9 through 1e9 and cost per allocated slot 0 through 1e9. Supply each parameter once. Invalid inputs return 422. |
| [OpenAPI](http://127.0.0.1:8765/openapi.json) | Typed input and response schemas |

The service accepts scenario parameters only. At 20% with value 1 and cost 0.005, inspect `methods.overall_dr.policies.U.net` for approximately +12.52. Intervals are available for the five stored cost-to-value ratios. Other valid ratios return point scenarios with no fabricated interval.

With the service running alone, use `python -m scripts.check_service 8765` in a second terminal. It checks 20 cases against the HTML and saved aggregates and deliberately sends invalid requests. On Windows, [the Docker harness](../scripts/Test-VoucherDocker.ps1) can run the isolated build, health and restart checks with `.\scripts\Test-VoucherDocker.ps1 -AuditPython (Get-Command python).Source`.

### Optional browser checks

With Node.js, Chrome and the Playwright package available to Node, run `node tests/dashboard.cjs --offline`. It checks 360 states at each of four widths. With the service on port 8765, run `node tests/dashboard.cjs` for the live controls, delayed responses and retry behavior. Screenshots go under `outputs/`. These are local proof-of-concept checks. They do not establish production reliability.
