"""Render publication figures solely from Phase 03 aggregate results."""
import argparse
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

CANVAS, PAPER, TINT = "#FAF9F6", "#FFFFFF", "#F0EDE6"
INK, SUB, ZERO = "#151E27", "#52606D", "#475569"
GRID, GRID_SOFT = "#DDD7CC", "#EAE5DC"
TEAL, BLUE, RUST, OCHRE = "#0E6655", "#2B5B84", "#B44B2A", "#9E6312"

mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10.5,
    "text.color": INK,
    "axes.facecolor": PAPER,
    "axes.labelcolor": SUB,
    "axes.labelsize": 9.8,
    "xtick.color": SUB,
    "ytick.color": SUB,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "axes.edgecolor": GRID,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "axes.axisbelow": True,
    "svg.fonttype": "path",
    "svg.hashsalt": "phase03",
})


def fmt(value, decimals=2):
    return f"{value:.{decimals}f}".replace(".", ",").replace("-", "−")


def signed_fmt(value, decimals=2):
    if value == 0:
        return fmt(0.0, decimals)
    return ("+" if value > 0 else "") + fmt(value, decimals)


def base(idx, title, subtitle, foot, section="PHÂN TÍCH DỮ LIỆU"):
    fig = plt.figure(figsize=(12, 6.6), facecolor=CANVAS)
    fig.add_artist(Line2D([.045, .085], [.962, .962], color=TEAL, lw=3.2, solid_capstyle="butt"))
    fig.text(.045, .922, f"LAZADA  ·  {idx:02d}  ·  {section}", fontsize=9.2,
             color=TEAL, weight="bold")
    fig.text(.045, .845, title, fontsize=18.5, weight="bold", color=INK)
    fig.text(.045, .792, subtitle, color=SUB, fontsize=10.5)
    fig.add_artist(Line2D([.045, .955], [.756, .756], color=GRID_SOFT, lw=.9))
    fig.add_artist(Line2D([.045, .955], [.102, .102], color=GRID, lw=1))
    fig.text(.045, .048, foot, fontsize=9.0, color=SUB)
    return fig


def plot_ci(ax, point, lo, hi, y, color, lw=2.1, size=68):
    crosses = lo <= 0 <= hi
    ax.hlines(y, lo, hi, color=color, linewidth=lw, zorder=3)
    ax.vlines([lo, hi], y - .11, y + .11, color=color, linewidth=max(1.2, lw - .5), zorder=3)
    if crosses:
        ax.scatter(point, y, s=size, facecolor=PAPER, edgecolor=color, linewidth=2.1, zorder=5)
    else:
        ax.scatter(point, y, s=size + 6, facecolor=color, edgecolor=PAPER, linewidth=1.1, zorder=5)


def forest(data):
    v = data["validation"]
    fig = base(1, "Chênh lệch phản hồi thay đổi ra sao khi điều chỉnh?",
               "Validation V  ·  Cờ can thiệp trừ đối chứng  ·  Đơn vị: điểm phần trăm (đpt)",
               "Khoảng 95% mô tả từ 2.000 lần bootstrap theo hồ sơ. Chấm lõi trắng biểu thị khoảng cắt mốc 0. Chưa xác nhận tác động nhân quả.")
    ax = fig.add_axes([.295, .205, .385, .475])
    keys = ["raw", "overall_ipw", "pair_ipw", "logit_ipw", "overall_dr", "pair_dr", "logit_dr"]
    labels = ["Chênh lệch thô", "IPW · Tỷ lệ chung", "IPW · Theo f43 và f44", "IPW · Logistic X",
              "AIPW · Tỷ lệ chung", "AIPW · Theo f43 và f44", "AIPW · Logistic X"]
    ax.axhspan(5.55, 6.45, color=TINT, alpha=.75, zorder=0)
    ax.axhline(5.5, color=GRID, lw=1)
    ax.axhline(2.5, color=GRID, lw=1)
    for j, (key, label) in enumerate(zip(keys, labels)):
        y = 6 - j
        color = [INK, BLUE, TEAL][(j + 2) // 3]
        value = data["V"]["gap"] if key == "raw" else v["estimates"][key]
        lower, upper = np.array(v["profile"][key]["ci"]) * 100
        plot_ci(ax, value * 100, lower, upper, y, color, lw=2.4 if j == 0 else 1.9,
                size=76 if j == 0 else 62)
        ax.text(-.63, y, label, transform=ax.get_yaxis_transform(), va="center",
                weight="bold" if j == 0 else "medium", color=color, fontsize=10.2)
        ax.text(1.06, y, signed_fmt(100 * value, 3), transform=ax.get_yaxis_transform(),
                color=color, weight="bold", va="center", fontsize=10.2)
        ax.text(1.30, y, f"[{signed_fmt(lower, 3)} đến {signed_fmt(upper, 3)}]",
                transform=ax.get_yaxis_transform(), va="center", fontsize=9.4, color=SUB)
    ax.text(-.63, 1.055, "Phương pháp", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.text(1.06, 1.055, "Ước lượng", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.text(1.30, 1.055, "Khoảng 95%", transform=ax.transAxes, color=SUB, fontsize=9.5, weight="bold")
    ax.set(yticks=[], ylim=(-.55, 6.55), xlim=(-.10, .70))
    ax.axvline(0, lw=1.5, color=ZERO, linestyle="--", zorder=2)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt(x, 1)))
    ax.grid(axis="x", color=GRID_SOFT, lw=.9)
    ax.set_xlabel("Điểm phần trăm (đpt)", labelpad=7)
    return fig


def balance(data, features):
    fig = base(2, "Đặc trưng giữa hai nhánh khác nhau đến mức nào?",
               "Mỗi chấm là 1 trong 82 đặc trưng có biến thiên  ·  |SMD| đo chênh lệch trung bình theo độ lệch chuẩn",
               "Vùng tô nhạt đánh dấu ngưỡng sàng lọc |SMD| < 0,1. Cân bằng trên biến quan sát được chưa xác nhận cơ chế phân nhóm.")
    ax = fig.add_axes([.24, .245, .615, .445])
    ax.axvspan(-.015, .1, color=TINT, alpha=.7, zorder=0)
    ax.text(.05, 2.38, "< 0,1", color=SUB, fontsize=8.5, ha="center", weight="bold")
    labels = ["Train · hai nhánh", "Validation · hai nhánh", "Validation so với train"]
    for j, (key, c) in enumerate(zip(["train_balance", "v_balance", "shift"], [RUST, TEAL, BLUE])):
        y = 2 - j
        pairs = sorted((abs(row[key]["smd"]), fname)
                       for fname, row in features.items() if row[key]["smd"] is not None)
        values = [p[0] for p in pairs]
        max_val, max_name = pairs[-1]
        offsets = np.zeros(len(values))
        bins = {}
        for i, val in enumerate(values):
            bin_id = int(val * 48)
            bins.setdefault(bin_id, []).append(i)
        for ids in bins.values():
            count = len(ids)
            step = min(.055, .42 / max(1, count - 1)) if count > 1 else 0
            offsets[ids] = (np.arange(count) - (count - 1) / 2) * step
        ax.scatter(values, y + offsets, color=c, s=26, alpha=.78, edgecolor=PAPER, linewidth=.4, zorder=3)
        tx = .135 if j == 1 else min(max_val + .035, .74)
        ax.annotate(f"max: {max_name} ({fmt(max_val, 3)})",
                    xy=(max_val, y + offsets[-1]),
                    xytext=(tx, y + (.30 if j != 1 else .24)),
                    fontsize=8.6, color=c, weight="bold",
                    arrowprops=dict(arrowstyle="-", color=c, lw=.9, alpha=.7))
        n = data["balance"][key]["count_ge_01"]
        ax.text(1.035, y, f"{n} / {len(values)}", transform=ax.get_yaxis_transform(), va="center",
                weight="bold", color=c, fontsize=11.5)
    ax.text(1.035, 1.045, "|SMD| ≥ 0,1", transform=ax.transAxes, color=SUB, fontsize=9.2, weight="bold")
    ax.set(yticks=[2, 1, 0], yticklabels=labels, ylim=(-.48, 2.52), xlim=(-.015, 1.02),
           xlabel="Trị tuyệt đối của Standardized Mean Difference (|SMD|)")
    ax.set_xticks(np.arange(0, 1.01, .1))
    ax.tick_params(axis="y", pad=12)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt(x, 1)))
    ax.axvline(.1, ls="--", lw=1.4, color=ZERO, zorder=2)
    ax.grid(axis="x", color=GRID_SOFT, lw=.9)
    return fig


def history(data):
    fig = base(3, "Điểm ưu tiên cao có đi cùng chênh lệch lớn hơn?",
               "Validation V  ·  Chia 5 nhóm bằng nhau theo xác suất được chọn lịch sử học từ train, từ thấp (Q1) đến cao (Q5)",
               "Tất cả 5 khoảng 95% theo hồ sơ đều cắt mốc 0 (chấm lõi trắng). Điểm lịch sử phản ánh chính sách cũ, chưa xác định động cơ cá nhân.")
    axs = [fig.add_axes(box) for box in [[.08, .225, .365, .435], [.565, .225, .375, .435]]]
    a, b = axs
    groups = data["historical"]["validation"]["cells"]
    for axis in axs:
        axis.set(ylim=(5.6, .4), yticks=range(1, 6), yticklabels=[f"Q{i}" for i in range(1, 6)])
        axis.grid(axis="x", color=GRID_SOFT, lw=.9)
        axis.tick_params(axis="y", pad=7)
        axis.tick_params(axis="x", labelsize=9.5, pad=6)
    a.set_xlim(0, 12.2)
    a.set_title("Phản hồi ở nhóm đối chứng (Z = 0)", loc="left", fontsize=11.5, pad=12, weight="bold", color=INK)
    a.set_xlabel("% phản hồi", labelpad=7)
    b.set_title("Chênh lệch giữa hai nhánh (Z=1 trừ Z=0)", loc="left", fontsize=11.5, pad=12, weight="bold", color=INK)
    b.axvline(0, color=ZERO, lw=1.4, ls="--", zorder=2)
    b.set_xlabel("Điểm phần trăm (đpt)  ·  Khoảng 95%", labelpad=7)
    b.set_xlim(-.8, 1.85)
    b.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt(x, 1)))
    for i in range(1, 6):
        group = groups[str(i)]
        pct = group["arms"][0]["rate"] * 100
        a.barh(i, pct, height=.48, color=BLUE if i < 5 else INK, alpha=.9, zorder=3)
        a.text(pct + .2, i, f"{fmt(pct)}%", va="center", weight="bold",
               color=BLUE if i < 5 else INK, fontsize=9.8)
        lo, hi = np.array(data["validation"]["profile"][f"Q{i}"]["ci"]) * 100
        val = group["gap"] * 100
        plot_ci(b, val, lo, hi, i, TEAL, lw=2.1, size=66)
        b.text(val, i - .25, signed_fmt(val), fontsize=9.5, color=TEAL, weight="bold", ha="center",
               bbox=dict(facecolor=PAPER, edgecolor="none", pad=1.0, alpha=.92), zorder=6)
    return fig


def support(data):
    fig = base(4, "Có đủ hồ sơ tương đồng để so hai nhánh?",
               "Phân phối xác suất dự đoán cờ can thiệp e(X)  ·  Hai nhánh càng chồng lấp, trọng số IPW càng ổn định",
               "Mỗi khoảng rộng 0,01. Tổng tỷ trọng mỗi nhánh bằng 100%. Vùng tô nhạt hai đầu đánh dấu đuôi cực trị (<0,05 và >0,95). Trục dọc khác thang.")
    for idx, (title, diagnostic) in enumerate([
            ("Train · fold kiểm tra (42,9% ở đuôi cực trị)", data["historical"]["train_diagnostic"]),
            ("Validation · dự đoán ngoài fold (0% ở đuôi cực trị)", data["validation"]["propensity"]["logit"])]):
        ax = fig.add_axes([.082 + idx * .495, .23, .372, .415])
        ax.set_title(title, loc="left", fontsize=11.0, weight="bold", pad=26, color=INK)
        ov_color = RUST if idx == 0 else TEAL
        ax.text(0, 1.045, f"Hệ số chồng lấp: {fmt(100 * diagnostic['overlap'], 1)}%", color=ov_color,
                transform=ax.transAxes, fontsize=10.2, weight="bold")
        ax.axvspan(0, .05, color=TINT, alpha=.9, zorder=0)
        ax.axvspan(.95, 1.0, color=TINT, alpha=.9, zorder=0)
        for arm, color, name in zip(diagnostic["arms"], [BLUE, RUST], ["Đối chứng (Z=0)", "Can thiệp (Z=1)"]):
            height = 100 * np.array(arm["hist"])
            edges = np.linspace(0, 1, 101)
            ax.stairs(height, edges, color=color, alpha=.15, fill=True, zorder=2)
            ax.stairs(height, edges, color=color, label=name, lw=1.7, zorder=3)
        ax.set(xlim=(0, 1), ylim=(0, None))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt(x, 1)))
        ax.grid(axis="y", color=GRID_SOFT, lw=.9)
        ax.set_xlabel("Xác suất dự đoán cờ can thiệp", labelpad=7)
        ax.set_ylabel("% dòng trong nhánh")
        ax.tick_params(axis="both", labelsize=9, pad=5)
        ax.legend(frameon=False, loc="upper center" if idx == 0 else "upper right", fontsize=9)
    return fig


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--dpi", type=int, default=200)
    args = p.parse_args()
    data = json.loads((args.source / "results.json").read_text())
    features = json.loads((args.source / "features.json").read_text())
    args.out.mkdir(parents=True, exist_ok=False)
    for name, fig in [("response", forest(data)), ("balance", balance(data, features)),
                      ("historical", history(data)), ("overlap", support(data))]:
        fig.savefig(args.out / f"{name}.png", dpi=args.dpi, facecolor=fig.get_facecolor())
        plt.close(fig)


if __name__ == "__main__":
    main()
