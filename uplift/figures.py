"""Phase 04 figures from public-safe aggregates, with no record-level dependencies."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

from eda.figures import (BLUE, GRID, GRID_SOFT, INK, PAPER, RUST, SUB, TEAL, TINT, ZERO,
                         base, fmt, plot_ci)


def signed(x, d=2):
    return ("+" if x > 0 else "") + fmt(x, d)


def calibration(data):
    fig = base(5, "Dự báo phản hồi có sát với tỷ lệ quan sát trên V?",
               "Mỗi điểm là 1 nhóm decile theo xác suất dự báo trong đúng nhánh quan sát  ·  Đường chéo là hiệu chuẩn hoàn hảo",
               "Chia thành 10 nhóm gần bằng nhau theo từng nhánh và mô hình. Giữ các điểm hòa cùng nhóm. Chưa hiệu chỉnh bằng V.",
               section="ĐÁNH GIÁ MÔ HÌNH")
    for arm, label in enumerate(("Đối chứng (Z = 0)", "Can thiệp (Z = 1)")):
        ax = fig.add_axes([.082 + .485 * arm, .215, .372, .455])
        ax.set_title(label, loc="left", color=INK, weight="bold", pad=12, fontsize=12)
        ax.plot([0, 18], [0, 18], ls="--", lw=1.25, color=ZERO, zorder=1)
        ax.text(10.0, 10.7, "Dự báo = Quan sát", color=SUB, fontsize=8.4, rotation=37, ha="center", va="bottom")
        for key, title, marker, color in [("primary", "Boosting", "o", TEAL),
                                           ("logistic", "Logistic L2", "D", RUST)]:
            cells = data["fit"]["fits"][key]["arms"][arm]["reliability"]
            p, y = [[c[k] * 100 for c in cells] for k in ("p", "y")]
            ax.plot(p, y, color=color, lw=1.2, alpha=.55, zorder=2)
            ax.scatter(p, y, s=56, color=color, marker=marker, label=title,
                       linewidths=.8, edgecolors=PAPER, zorder=4)
        ax.grid(color=GRID_SOFT, lw=.85)
        ax.set(xlim=(-.4, 18), ylim=(-.4, 18), xticks=range(0, 19, 3), yticks=range(0, 19, 3))
        ax.set_xlabel("Trung bình dự báo (%)", labelpad=7)
        ax.set_ylabel("Phản hồi quan sát (%)", labelpad=6)
    fig.legend(handles=[Line2D([], [], color=TEAL, marker="o", lw=1.4, markersize=6, label="Boosting"),
                        Line2D([], [], color=RUST, marker="D", lw=1.4, markersize=5.5, label="Logistic L2")],
               loc="center right", bbox_to_anchor=(.955, .93), ncol=2, frameon=False, fontsize=9.5)
    return fig


def swaps(data):
    v, check = data["validation"], data["check"]
    raw = data["profile"]["intervals"]["20"]["raw"]
    fig = base(6, "Điều gì xảy ra ở những suất được chuyển từ R sang U?",
               "Validation V  ·  Cùng 20% số suất (10.898 suất, đổi 3.684 suất)  ·  Điểm dự báo từ train đối chiếu với quan sát trên V",
               "Vạch ngang là khoảng 95% mô tả khi lấy mẫu lại theo hồ sơ và xếp lại danh sách. Chấm lõi trắng biểu thị khoảng cắt mốc 0.",
               section="ĐÁNH GIÁ MÔ HÌNH")
    for i in range(2):
        ax = fig.add_axes([.06 + .485 * i, .215, .395, .44])
        ax.set_ylim(-.52, 1.65)
        ax.set_yticks([])
        ax.set_xlim((-2.3, 3.9) if not i else (-33, 34))
        ax.set_title(("Chênh lệch trong từng nhóm bất đồng", "U trừ R trên toàn bộ lô V")[i],
                     fontsize=12, color=INK, weight="bold", loc="left", pad=14)
        ax.axvline(0, color=ZERO, ls="--", linewidth=1.3, zorder=2)
        ax.grid(axis="x", color=GRID_SOFT, lw=.9)
        ax.set_xlabel(("Điểm phần trăm (đpt)", "Phản hồi trên 10.000 dòng đủ điều kiện")[i], labelpad=7)
        if i == 0:
            for y, key, name in [(1, "A", "A  ·  Chỉ U chọn"), (0, "B", "B  ·  Chỉ R chọn")]:
                group = v["groups"][key]
                p, actual = 100 * group["predicted_gap"], 100 * group["gap"]
                lo, hi = np.array(raw["g" + key]["ci"]) * 100
                ax.text(.02, y + .38, name, transform=ax.get_yaxis_transform(), weight="bold", fontsize=10, color=INK)
                plot_ci(ax, actual, lo, hi, y, TEAL, lw=2.1, size=68)
                ax.scatter(p, y, s=68, color=BLUE, marker="D", edgecolor=PAPER, linewidth=.9, zorder=5)
                ax.text(p, y - .27, f"Dự báo {signed(p)}", color=BLUE, ha="center", fontsize=9, weight="bold",
                        bbox=dict(facecolor=PAPER, edgecolor="none", pad=1.2, alpha=.85))
                ax.text(actual, y - .27, f"Quan sát {signed(actual)}", color=TEAL, ha="center", fontsize=9, weight="bold",
                        bbox=dict(facecolor=PAPER, edgecolor="none", pad=1.2, alpha=.85))
        else:
            ax.text(-.01, 1.01, "← Nghiêng về R", transform=ax.transAxes, fontsize=8.2, color=SUB, ha="left")
            ax.text(1.01, 1.01, "Nghiêng về U →", transform=ax.transAxes, fontsize=8.2, color=SUB, ha="right")
            for y, key, title, color in [(1, "predicted", "Dự báo (không thể âm)", BLUE),
                                         (0, "observed", "Quan sát trên V", TEAL)]:
                value = check["point"][key]
                lo, hi = check["intervals"]["profile"][key]
                if key == "observed":
                    plot_ci(ax, value, lo, hi, y, color, lw=2.2, size=72)
                else:
                    ax.hlines(y, lo, hi, lw=1.6, color=color, zorder=3)
                    ax.vlines([lo, hi], y - .05, y + .05, color=color, lw=1.25, zorder=4)
                    ax.scatter(value, y, s=28, color=color, marker="D", zorder=5)
                ax.text(.02, y + .38, title, transform=ax.get_yaxis_transform(), weight="bold", fontsize=10,
                        color=INK, bbox=dict(facecolor=PAPER, edgecolor="none", pad=1))
                ax.text(.98, y + .38, f"[{signed(lo)} đến {signed(hi)}]", transform=ax.get_yaxis_transform(),
                        ha="right", color=color, fontsize=9.5, bbox=dict(facecolor=PAPER, edgecolor="none", pad=1))
                ax.text(value, y - .27, signed(value), ha="center", color=color, weight="bold", fontsize=10.5)
    fig.legend(handles=[Line2D([], [], color=BLUE, marker="D", lw=0, markersize=6.5, label="Dự báo từ mô hình"),
                        Line2D([], [], color=TEAL, marker="o", lw=1.8, markersize=6.5, label="Quan sát trên V (khoảng 95%)")],
               loc="center right", bbox_to_anchor=(.955, .93), ncol=2, frameon=False, fontsize=9.2)
    return fig


def allocation(data):
    q = data["validation"]["groups"]["quintiles"]
    k = data["validation"]["ranking"]["budgets"]["20"]["k"]
    fig = base(7, "Hai quy tắc tập trung số suất vào đâu?",
               "Tỷ trọng trong mỗi danh sách (%)  ·  Q1 gồm 20% dòng có điểm thấp nhất, Q5 cao nhất  ·  Chia nhóm riêng từng biểu đồ",
               "Điểm nền dự báo phản hồi ở đối chứng. Điểm lịch sử dự báo cờ can thiệp của train. Không suy ra động cơ cá nhân từ các nhóm này.",
               section="ĐÁNH GIÁ MÔ HÌNH")
    for i, (field, title) in enumerate([("baseline", "Theo điểm phản hồi nền (p₀)"),
                                        ("history", "Theo điểm phân bổ lịch sử")]):
        ax = fig.add_axes([.062 + i * .482, .21, .40, .465])
        ax.set_title(title, loc="left", color=INK, weight="bold", fontsize=12, pad=12)
        positions = np.arange(5)
        for key, shift, color, label in (("R", -.19, RUST, "R · Phản hồi"),
                                         ("U", .19, TEAL, "U · Hiệu dự báo")):
            values = np.array([100 * cell["allocated"][key] / k for cell in q[field]["cells"]])
            bars = ax.bar(positions + shift, values, width=.35, color=color, label=label, zorder=3)
            labels = ["0" if x == 0 else ("<0,1" if x < .1 else fmt(x, 1)) for x in values]
            ax.bar_label(bars, labels, padding=3, color=color, fontsize=8.8, weight="bold")
        ax.grid(axis="y", color=GRID_SOFT, lw=.9)
        ax.set_xticks(positions, ["Q1", "Q2", "Q3", "Q4", "Q5"])
        ax.set(ylim=(0, 102), yticks=np.arange(0, 101, 20))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x)}%"))
        ax.tick_params(axis="x", pad=8)
    fig.legend(handles=[Line2D([], [], color=RUST, lw=7, label="R · Phản hồi"),
                        Line2D([], [], color=TEAL, lw=7, label="U · Hiệu dự báo")],
               loc="center right", bbox_to_anchor=(.955, .93), ncol=2, frameon=False, fontsize=9.5)
    return fig


def sensitivity(data):
    r = data["validation"]["ranking"]
    ci = data["profile"]["intervals"]
    fig = base(8, "Kết quả trên V có phụ thuộc vào cách huấn luyện và số suất?",
               "U trừ R trong cùng mô hình  ·  Phản hồi trên 10.000 dòng đủ điều kiện  ·  Validation V",
               "Mỗi dòng dùng cùng lô V và 2.000 mẫu bootstrap theo hồ sơ. Chấm lõi trắng biểu thị mọi khoảng đều cắt 0. Chưa điều chỉnh đa so sánh.",
               section="ĐÁNH GIÁ MÔ HÌNH")
    rows = []
    for pct in ("20", "5", "10", "40"):
        rows.append(("Boosting · " + pct + "%", r["budgets"][pct]["D"], ci[pct]["raw"]["D"]["ci"]))
    for key, name in (("drop_pair", "Bỏ f43 và f44"), ("restored", "Khôi phục trùng V"),
                      ("linear", "Logistic L2")):
        ref = key + "_vs_" + key + "_R"
        rows.append((name + " · 20%", r[ref]["D"], ci["20"][ref]["D"]["ci"]))
    ax = fig.add_axes([.285, .20, .395, .485])
    ax.axhspan(5.55, 6.45, color=TINT, alpha=.8, zorder=0)
    ax.axvline(0, color=ZERO, ls="--", lw=1.4, zorder=2)
    ax.grid(axis="x", color=GRID_SOFT, lw=.9)
    ax.axhline(2.5, color=GRID, lw=1)
    for i, (name, point, (lo, hi)) in enumerate(rows):
        y = 6 - i
        color = TEAL if i == 0 else (BLUE if i < 4 else SUB)
        plot_ci(ax, point, lo, hi, y, color, lw=2.5 if i == 0 else 1.8, size=82 if i == 0 else 58)
        ax.text(-.60, y, name, va="center", transform=ax.get_yaxis_transform(), color=color,
                weight="bold" if i == 0 else "medium", fontsize=10.2)
        ax.text(1.06, y, signed(point), va="center", transform=ax.get_yaxis_transform(), color=color,
                weight="bold", fontsize=10.2)
        ax.text(1.28, y, f"[{signed(lo)} đến {signed(hi)}]", va="center",
                transform=ax.get_yaxis_transform(), color=SUB, fontsize=9.5)
    ax.text(-.60, 1.055, "Kịch bản kiểm tra", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.text(1.06, 1.055, "Ước lượng", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.text(1.28, 1.055, "Khoảng 95%", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.text(.26, 1.015, "← Nghiêng về R", transform=ax.transAxes, color=SUB, fontsize=8.4, ha="center")
    ax.text(.80, 1.015, "Nghiêng về U →", transform=ax.transAxes, color=SUB, fontsize=8.4, ha="center")
    ax.set(xlim=(-30, 21), ylim=(-.55, 6.55), yticks=[])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: signed(x, 0)))
    ax.tick_params(axis="x", pad=6)
    ax.set_xlabel("Chênh lệch U − R trên 10.000 dòng đủ điều kiện", labelpad=7)
    return fig


def panels(data):
    return {fn.__name__: fn(data) for fn in (calibration, swaps, allocation, sensitivity)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--dpi", type=int, default=200)
    args = parser.parse_args()
    datasets = {name: json.loads((args.source / (name + ".json")).read_text(encoding="utf8"))
                for name in ("fit", "validation", "profile", "check")}
    args.out.mkdir(parents=True, exist_ok=False)
    for key, fig in panels(datasets).items():
        fig.savefig(args.out / (key + ".png"), dpi=args.dpi, facecolor=fig.get_facecolor())
        plt.close(fig)
