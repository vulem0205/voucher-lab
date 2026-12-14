"""Decision figures use only the verified, final aggregate files."""
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from eda.figures import (BLUE, CANVAS, GRID, GRID_SOFT, INK, OCHRE, PAPER, RUST, SUB, TEAL,
                         TINT, ZERO, plot_ci)
from .verify import verify

MODELS = {"overall": "Tỷ lệ chung", "pair": "Theo f43 và f44", "logit": "Logistic trên X"}
METHODS = {f"{key}_{suffix}": f"{name} · {label}"
           for suffix, label in (("ipw", "IPW"), ("dr", "AIPW")) for key, name in MODELS.items()}


def axes_range(data):
    lo, hi = min(data.min(), 0.), max(data.max(), 0.)
    margin = max(.1 * (hi - lo), .1)
    return lo - margin, hi + margin


def fmt(value):
    return f"{value:+.2f}".replace(".", ",").replace("-", "−") if value else "0,00"


def intro(number, title, subtitle, footer):
    f = plt.figure(figsize=(12, 6.6), facecolor=CANVAS)
    f.add_artist(Line2D([.045, .085], [.962, .962], color=TEAL, lw=3.2, solid_capstyle="butt"))
    f.text(.045, .922, f"LAZADA  ·  {number:02d}  ·  ĐÁNH GIÁ CHÍNH SÁCH",
           color=TEAL, fontsize=9.2, weight="bold")
    f.text(.045, .845, title, fontsize=18.5, weight="bold", color=INK)
    f.text(.045, .792, subtitle, color=SUB, fontsize=10.5)
    f.add_artist(Line2D([.045, .955], [.756, .756], color=GRID_SOFT, lw=.9))
    f.add_artist(Line2D([.045, .955], [.098, .098], color=GRID, lw=1))
    f.text(.045, .045, footer, fontsize=9.0, color=SUB)
    return f


def forest(d):
    f = intro(9, "Cùng 20% số suất, đổi từ R sang U có lợi thế rõ ràng?",
              "Đánh giá cuối F (127.177 dòng)  ·  Chênh lệch phản hồi trên 10.000 dòng đủ điều kiện  ·  Bên phải 0 nghiêng về U",
              "Khoảng 95% mô tả từ 2.000 mẫu bootstrap theo hồ sơ. Chấm lõi trắng biểu thị cả 7 khoảng đều cắt mốc 0. Sáu hàng điều chỉnh dùng chung dữ liệu.")
    ax = f.add_axes([.275, .195, .385, .485])
    rows = [("Chênh lệch chính D₂₀", d["raw"]["20"]["D"])]
    rows += [(title, d["methods"][k]["budgets"]["20"]["U_minus_R"]) for k, title in METHODS.items()]
    ax.axhspan(5.55, 6.45, color="#FCF6EB", alpha=.95, zorder=0)
    ax.axvline(0, color=ZERO, ls="--", lw=1.4, zorder=2)
    ax.axhline(5.5, color=GRID, lw=1)
    ax.axhline(2.5, color=GRID, lw=1)
    ax.grid(axis="x", color=GRID_SOFT, lw=.9)
    for i, (name, stats) in enumerate(rows):
        y = 6 - i
        color = OCHRE if not i else (BLUE if i < 4 else TEAL)
        val, (lo, hi) = stats["point"], stats["ci"]
        plot_ci(ax, val, lo, hi, y, color, lw=2.5 if not i else 1.85, size=82 if not i else 60)
        ax.text(-.58, y, name, color=INK if not i else color,
                weight="bold" if not i else "medium", transform=ax.get_yaxis_transform(),
                va="center", fontsize=10.2)
        ax.text(1.05, y, fmt(val), color=INK if not i else color, weight="bold",
                transform=ax.get_yaxis_transform(), va="center", fontsize=10.2)
        ax.text(1.27, y, f"[{fmt(lo)} đến {fmt(hi)}]", color=SUB,
                transform=ax.get_yaxis_transform(), va="center", fontsize=9.5)
    ax.text(-.58, 1.055, "Phương pháp", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.text(1.05, 1.055, "Ước lượng", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.text(1.27, 1.055, "Khoảng 95%", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.text(.18, 1.015, "← Nghiêng về R", transform=ax.transAxes, color=SUB, fontsize=8.4, ha="center")
    ax.text(.72, 1.015, "Nghiêng về U →", transform=ax.transAxes, color=SUB, fontsize=8.4, ha="center")
    ax.set(yticks=[], ylim=(-.55, 6.55))
    ax.xaxis.set_major_locator(MaxNLocator(6, integer=True))
    ax.tick_params(axis="x", pad=6)
    ax.set_xlabel("Chênh lệch U − R trên 10.000 dòng đủ điều kiện", labelpad=7)
    return f


def curves_panel(d, curves, centered):
    if centered:
        title = "Xếp hạng có hơn phân ngẫu nhiên tại cùng độ phủ?"
        note = "Đường Qini đã trừ random  ·  0 là mốc phân ngẫu nhiên  ·  Đường dọc đứt tại hạn mức chính 20%"
    else:
        title = "Chênh lệch so với không phân thay đổi ra sao?"
        note = "Lợi ích tích lũy L so với không phân  ·  Đường chấm xám là phân ngẫu nhiên  ·  Đường dọc tại hạn mức chính 20%"
    f = intro(11 if centered else 10, title, note,
              "Trục ngang là tỷ lệ được phân (%). Trục dọc là phản hồi trên 10.000 dòng đủ điều kiện. Đường biểu diễn ước lượng điểm trên F.")
    key = "qini" if centered else "gain"
    values = np.array([curves[m][policy][key]["point"] for m in METHODS for policy in ("U", "R")])
    limits = axes_range(values)
    q = 100 * np.array(d["grid"])
    for i, (name, title) in enumerate(METHODS.items()):
        row, col = divmod(i, 3)
        ax = f.add_axes([.067 + .311 * col, .488 - .305 * row, .262, .198])
        ax.set_title(title, color=INK, weight="bold", fontsize=10.2, loc="left", pad=7)
        ax.grid(axis="y", color=GRID_SOFT, lw=.8)
        ax.axvline(20, color=ZERO, ls=":", lw=1.1, zorder=1)
        ax.axhline(0, color=ZERO, lw=.95, zorder=1)
        if not centered:
            ax.plot(q, curves[name]["random"][key]["point"], color=SUB, lw=1.5, ls=":", zorder=2)
        yr = np.array(curves[name]["R"][key]["point"])
        yu = np.array(curves[name]["U"][key]["point"])
        ax.plot(q, yu, color=TEAL, lw=1.8, zorder=3)
        ax.plot(q, yr, color=RUST, lw=1.8, ls="--", zorder=4)
        ax.scatter(q[20], yr[20], s=34, marker="s", color=RUST, edgecolor=PAPER, lw=.8, zorder=5)
        ax.scatter(q[20], yu[20], s=34, color=TEAL, edgecolor=PAPER, lw=.8, zorder=6)
        if i == 0:
            ax.text(22.5, limits[1] * .88, "20%", fontsize=8, color=ZERO, weight="bold")
        ax.set(xlim=(0, 100), ylim=limits, xticks=np.arange(0, 101, 20))
        ax.yaxis.set_major_locator(MaxNLocator(4, integer=True))
        ax.tick_params(labelsize=8.5, pad=3)
    f.legend(handles=[Line2D([], [], color=TEAL, lw=1.8, marker="o", label="U · Hiệu dự báo"),
                      Line2D([], [], color=RUST, lw=1.8, marker="s", ls="--", label="R · Phản hồi")],
             loc="center right", bbox_to_anchor=(.955, .93), ncol=2, frameon=False, fontsize=9.4)
    return f


def net_value(costs):
    f = intro(12, "Ở mức 20%, chi phí nào làm mất phần giá trị tăng thêm?",
              "Giá trị ròng giả định trên 10.000 dòng đủ điều kiện  ·  Quy ước mỗi phản hồi tăng thêm = 1 đơn vị",
              "Trục ngang là chi phí mỗi suất / giá trị một phản hồi (%). Vùng tô là khoảng 95% theo từng mức của U. Đường ngang y = 0 là điểm hòa vốn.")
    bounds = np.array([a["ci"] for m in METHODS for p in ("U", "R") for a in costs[m]["20"][p]])
    limits = axes_range(bounds)
    for i, (name, title) in enumerate(METHODS.items()):
        row, col = divmod(i, 3)
        ax = f.add_axes([.067 + .311 * col, .488 - .305 * row, .262, .198])
        ax.set_title(title, color=INK, weight="bold", fontsize=10.2, loc="left", pad=7)
        ax.grid(axis="y", color=GRID_SOFT, lw=.8)
        ax.axhline(0, color=ZERO, lw=1.2, ls="--", zorder=2)
        for policy, color in (("R", RUST), ("U", TEAL)):
            cases = costs[name]["20"][policy]
            x = [item["ratio"] * 100 for item in cases]
            y = [item["net"] for item in cases]
            if policy == "U":
                lo, hi = np.asarray([a["ci"] for a in cases]).T
                ax.fill_between(x, lo, hi, color=color, alpha=.13, zorder=1)
            ax.plot(x, y, marker="o" if policy == "U" else "s", markersize=4.2,
                    color=color, lw=1.8 if policy == "U" else 1.5,
                    markeredgewidth=.5, markeredgecolor=PAPER, zorder=4 if policy == "U" else 3)
        if i == 0:
            ax.text(1.98, 2.8, "Hòa vốn", fontsize=7.8, color=ZERO, ha="right", weight="bold")
        ax.set(xlim=(-.08, 2.08), ylim=limits, xticks=[0, 0.5, 1, 2])
        ax.set_xticklabels(["0%", "0,5%", "1%", "2%"])
        ax.yaxis.set_major_locator(MaxNLocator(4, integer=True))
        ax.tick_params(labelsize=8.4, pad=3)
    f.legend(handles=[Line2D([], [], color=c, marker=m, lw=1.8, label=label) for c, m, label in
                      [(TEAL, "o", "U · Hiệu dự báo (kèm vùng 95%)"), (RUST, "s", "R · Phản hồi")]],
             loc="center right", bbox_to_anchor=(.955, .93), frameon=False, ncol=2, fontsize=9.2)
    return f


def alternatives(d):
    f = intro(13, "Lợi thế phụ thuộc vào quy tắc dùng để so sánh",
              "Cùng 20% số suất trên F  ·  Chênh lệch phản hồi trên 10.000 dòng đủ điều kiện  ·  Khoảng 95% ghép cặp",
              "Mỗi hàng là một kịch bản ước lượng trên cùng mẫu. Chấm đặc: khoảng nằm hoàn toàn trên 0; chấm lõi trắng: khoảng cắt mốc 0. Đối chiếu chính D₂₀ nằm ở hình 09.")
    col_specs = [
        ("U trừ Random", "6/6 khoảng > 0", TEAL),
        ("R trừ Random", "6/6 khoảng chứa 0", RUST),
        ("U trừ R", "6/6 khoảng chứa 0", BLUE),
    ]
    for i, (label, badge, color) in enumerate(col_specs):
        ax = f.add_axes([.232 + .248 * i, .22, .218, .425])
        ax.set_title(label, color=color, weight="bold", pad=22, fontsize=11.8)
        ax.text(.5, 1.035, badge, transform=ax.transAxes, ha="center",
                fontsize=8.6, color=color if i == 0 else SUB, weight="bold")
        ax.set(xlim=(-12, 28), ylim=(-.55, 5.55), xticks=[-10, 0, 10, 20], yticks=[])
        for row_idx in (1, 3, 5):
            ax.axhspan(row_idx - .5, row_idx + .5, color=TINT, alpha=.45, zorder=0)
        ax.axvline(0, ls="--", color=ZERO, lw=1.3, zorder=2)
        ax.grid(axis="x", color=GRID_SOFT, lw=.85)
        ax.axhline(2.5, color=GRID, lw=1)
        for j, (k, title) in enumerate(METHODS.items()):
            b = d["methods"][k]["budgets"]["20"]
            stat = b[("U", "R")[i]]["vs_random"] if i < 2 else b["U_minus_R"]
            y = 5 - j
            plot_ci(ax, stat["point"], stat["ci"][0], stat["ci"][1], y, color, lw=2.0, size=54)
            if i == 0:
                ax.text(-.86, y, title, va="center", color=INK, transform=ax.get_yaxis_transform(), fontsize=9.8)
        ax.tick_params(axis="x", pad=5, labelsize=9)
    f.text(.58, .135, "Chênh lệch phản hồi trên 10.000 dòng đủ điều kiện", ha="center",
           fontsize=9.5, color=SUB)
    return f


def render(folder, out, dpi=200):
    d, curves, costs = verify(folder)
    if not all(k in d["methods"] for k in METHODS):
        raise ValueError("Report unavailable methods explicitly before drawing")
    out.mkdir(parents=True, exist_ok=False)
    for name, fig in (("contrast", forest(d)), ("gain", curves_panel(d, curves, False)),
                      ("qini", curves_panel(d, curves, True)), ("economics", net_value(costs)),
                      ("comparators", alternatives(d))):
        fig.savefig(out / (name + ".png"), dpi=dpi, facecolor=fig.get_facecolor())
        plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--dpi", type=int, default=200)
    args = parser.parse_args()
    render(args.folder, args.out, args.dpi)
