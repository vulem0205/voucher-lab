"""Render the README comparison from verified, published aggregates only."""
from html import escape
from pathlib import Path
import sys

from policy.verify import verify

ROOT = Path(__file__).resolve().parents[1]
INK, SUB, PINE, BLUE = "#151e27", "#465765", "#0e6655", "#2b5b84"


def chart(summary):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="418" '
        'viewBox="0 0 1100 418" role="img" aria-labelledby="title desc">',
        '<title id="title">Two benchmarks for the same uplift ranking</title>',
        '<desc id="desc">At 20 percent capacity, all six adjusted intervals include zero '
        'against response ranking and lie above zero against random allocation.</desc>',
        '<rect width="1100" height="418" fill="#f8f6f1" rx="12"/>',
    ]

    def text(x, y, caption, size=16, color=INK, weight=400, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-family="Segoe UI,Arial,sans-serif" '
                     f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
                     f'fill="{color}">{escape(caption)}</text>')

    def line(a, b, c, d, color, width):
        parts.append(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" '
                     f'stroke="{color}" stroke-width="{width}"/>')

    text(24, 32, "VOUCHER LAB     /     FINAL SAMPLE     /     20% CAPACITY", 15, PINE, 700)
    text(1074, 32, "Responses per 10,000 eligible rows", 16, SUB, anchor="end")
    line(24, 49, 1076, 49, "#ddd8ce", 1)
    text(24, 87, "Adjustment", 19, INK, 700)
    text(24, 113, "Estimator / assignment", 15, SUB)
    labels = [("overall", "Pooled"), ("pair", "f43 / f44"), ("logit", "Logistic")]
    methods = [(f"{name}_{est}", f"{title}   /   {label}", color)
               for est, title, color in [("ipw", "IPW", BLUE), ("dr", "DR", PINE)]
               for name, label in labels]
    for i, (_, label, color) in enumerate(methods):
        text(24, 148 + 34 * i, label, 17, color, 600)
    for left, title, subtitle, key in (
        (238, "Uplift vs response ranking", "All six intervals include zero", "response"),
        (675, "Uplift vs random allocation", "All six intervals are above zero", "random"),
    ):
        text(left, 87, title, 21, INK, 700)
        text(left, 113, subtitle, 16, SUB)

        def x(v):
            return round(left + 8 * (10 + v), 2)

        for t in range(-10, 31, 10):
            line(x(t), 126, x(t), 332, "#475569" if not t else "#ddd8ce", 1.6 if not t else 1)
            text(x(t), 354, str(t) if t <= 0 else f"{t:+}", 15, SUB, anchor="middle")
        for i, (method, _, color) in enumerate(methods):
            data = summary["methods"][method]["budgets"]["20"]
            result = data["U_minus_R"] if key == "response" else data["U"]["vs_random"]
            lo, hi = result["ci"]
            mid = result["point"]
            if result["missing"] or not -10 <= lo <= mid <= hi <= 30 or (lo <= 0) != (key == "response"):
                raise ValueError("Check bounds and captions against the source intervals")
            y = 142 + 34 * i
            line(x(lo), y, x(hi), y, color, 2.6)
            for v in (lo, hi):
                line(x(v), y - 5, x(v), y + 5, color, 2)
            fill = "#ffffff" if lo <= 0 <= hi else color
            parts.append(f'<circle cx="{x(mid)}" cy="{y}" r="5.6" fill="{fill}" stroke="{color}" stroke-width="2.7"/>')
            text(left + 397, y + 5, f"{mid:+.2f}", 17, color, 600, "end")
    line(24, 372, 1076, 372, "#ddd8ce", 1)
    text(24, 400, "Dots show estimates. Lines show descriptive 95% intervals from 2,000 paired profile bootstrap draws.", 16, SUB)
    return "\n".join(parts + ["</svg>", ""])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Supply a new output SVG path")
    aggregate, _, _ = verify(ROOT / "docs/phase05")
    with Path(sys.argv[1]).open("x", encoding="utf8", newline="\n") as out:
        out.write(chart(aggregate))
