"""Rebuild four observed comparisons in SQLite from aggregate counts only."""
from contextlib import closing
import json
from math import isclose
from pathlib import Path
import sqlite3

from policy.verify import verify

ROOT = Path(__file__).resolve().parents[1]
BUDGETS = (5, 10, 20, 40)


def calculate(summary):
    sql = (ROOT / "sql/voucher_audit.sql").read_text(encoding="utf8")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only = ON")
        rows = [dict(row) for row in db.execute(sql, {"summary": json.dumps(summary)})]
    expected = [pct for pct in BUDGETS if str(pct) in summary["raw"]]
    if not expected or [row["pct"] for row in rows] != expected:
        raise ValueError("Missing or inconsistent aggregate cells")
    return rows


def reconcile(summary):
    rows = calculate(summary)
    if len(rows) != len(BUDGETS):
        raise ValueError("Missing a registered capacity")
    for row in rows:
        pct = row["pct"]
        saved = summary["raw"][str(pct)]
        if (row["k"] != saved["k"] or row["swaps"] != saved["swaps"]["point"]):
            raise ValueError(f"Allocation mismatch at {pct}%")
        for column, key in (("per_swap", "per_swap"), ("per_eligible", "D")):
            actual, target = row[column], saved[key]["point"]
            if actual is None or not isclose(actual, target, rel_tol=0, abs_tol=1e-10):
                raise ValueError(f"{key} mismatch at {pct}%")
    return rows


def main():
    summary, _, _ = verify(ROOT / "docs/phase05")
    rows = reconcile(summary)
    print(f"SQLite {sqlite3.sqlite_version} | observed U - R | per 10,000")
    print("budget      k  shared   swaps     per swap   per eligible")
    for r in rows:
        print(f"{r['pct']:5}% {r['k']:6} {r['shared']:7} {r['swaps']:7}"
              f" {r['per_swap']:+12.6f} {r['per_eligible']:+14.6f}")


if __name__ == "__main__":
    main()
