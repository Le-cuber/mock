# -*- coding: utf-8 -*-
"""
code_04_figure_generator_english_v2.py — 出图（英文版）。

v4 相对 v3 新增场景 2/3 的三张图：
  fig_22  运动学行程时间（档位 × 距离）
  fig_23  随机时长下的目标分布（蒙特卡洛）
  fig_24  三种重排策略在行车故障下的等待代价

1) fig_01~fig_12  灵敏度图：读 _sweep/{coarse,fine}/sweep_results.csv 重画（不重跑求解）
2) fig_13~fig_17  基线对比：读 _baseline 的实测表与优化排程
3) fig_18~fig_19  甘特图：行车视角 / 设备视角
4) fig_20~fig_21  示意图：轨道布置 / 求解流程
5) fig_22~fig_24  场景 2/3：运动学行程、随机时长分布、重排策略对比

出图规范（沿用 v2）：每张同时落 PNG(300dpi) + PDF(矢量)，pdf.fonttype=42。
"""
import json
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(r"D:\NewSoftware-EnglishOnly\MCM_Solver")
SWEEP = ROOT / "_sweep"
BASE = ROOT / "_baseline"
FIG = ROOT / "fig_en"

C_BASE = "#7f8c8d"      # baseline (grey-blue)
C_OPT = "#c0392b"       # optimised (red)
C_ACC = "#2471a3"       # accent (blue)

SEG_EN = {"BOF2LF": "BOF→LF", "BOF2RH": "BOF→RH", "LF2RH": "LF→RH",
          "LF2CC": "LF→CC", "RH2CC": "RH→CC", "CC2SLAG": "CC→slag"}
ORDER = ["BOF2LF", "BOF2RH", "LF2RH", "LF2CC", "RH2CC", "CC2SLAG"]

SEG_STYLE = {
    "BOF2LF":   ("#1f6fa8", "BOF→LF (loaded)"),
    "BOF2RH":   ("#4e9ac9", "BOF→RH (loaded)"),
    "LF2RH":    ("#8abfdd", "LF→RH (loaded)"),
    "LF2CC":    ("#96322a", "LF→CC (loaded)"),
    "RH2CC":    ("#d9736a", "RH→CC (loaded)"),
    "CC2SLAG":  ("#6e7b7f", "CC→slag (empty)"),
    "SLAG2REP": ("#a9b0b3", "slag→repair (empty)"),
    "REP2BOF":  ("#cfd4d6", "repair→BOF (empty)"),
}
KIND_STYLE = {"LF": "#2471a3", "RH": "#6c5b9e", "CAST": "#c0392b"}

# 灵敏度组：中文组名 → (英文组名, 英文横轴标签)
GROUP_EN = {
    "G1_行车速度":   ("G1 Crane travel speed", "Travel speed (m/min)"),
    "G2_安全间距":   ("G2 Corridor safety gap", "Safety gap (m)"),
    "G3_段时长缩放": ("G3 Global duration scale", "Duration scaling factor"),
    "G4_LF_PROC":   ("G4 LF processing time", "LF processing time (min)"),
    "G4_CAST":      ("G4 Casting time", "Casting time (min)"),
    "G5_车队规模":   ("G5 Fleet size", "450-t cranes available"),
    "G7_150T参与":   ("G7 150-t cranes on empty returns", "150-t cranes used"),
    "G6_超窗权重":   ("G6 Tardiness weight", "Tardiness weight"),
}
# 类别型横轴：按 x 值逐点映射，避免 INFEASIBLE 的点被过滤后标签错位
XTICK_EN = {"G5_车队规模": {3: "3", 2: "2", 1: "1"},
            "G7_150T参与": {0: "No", 1: "Yes"}}
COARSE_ORDER = ["G1_行车速度", "G2_安全间距", "G3_段时长缩放", "G4_LF_PROC",
                "G4_CAST", "G5_车队规模", "G7_150T参与", "G6_超窗权重"]
FINE_ORDER = ["G3_段时长缩放", "G4_LF_PROC", "G5_车队规模", "G6_超窗权重"]


def setup_font() -> str:
    from matplotlib import font_manager as fm
    have = {f.name for f in fm.fontManager.ttflist}
    for cand in ("Times New Roman", "Nimbus Roman", "DejaVu Sans"):
        if cand in have:
            plt.rcParams["font.family"] = "sans-serif"
            plt.rcParams["font.sans-serif"] = [cand, "DejaVu Sans"]
            break
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 300
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    return plt.rcParams["font.sans-serif"][0]


def save(fig, stem: str) -> Path:
    fig.tight_layout()
    png = FIG / f"{stem}.png"
    fig.savefig(png, bbox_inches="tight")
    fig.savefig(FIG / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)
    return png


# --------------------------------------------------------------------------- #
# 灵敏度图（读已有结果，不重跑求解）
# --------------------------------------------------------------------------- #
def load_sweep(phase: str) -> pd.DataFrame:
    return pd.read_csv(SWEEP / phase / "sweep_results.csv")


def plot_group(df: pd.DataFrame, gname: str, no: int, stem: str,
               phase_label: str) -> Path | None:
    d = df[df["group"] == gname].copy()
    d = d[pd.to_numeric(d["W_star"], errors="coerce").notna()]
    d = d[pd.to_numeric(d["W_wait"], errors="coerce").notna()]
    if len(d) < 2:
        return None
    d = d.sort_values("x")
    xs = d["x"].astype(float).tolist()
    ws = d["W_star"].astype(int).tolist()
    ww = d["W_wait"].astype(int).tolist()
    title, xlabel = GROUP_EN[gname]

    fig, ax1 = plt.subplots(figsize=(6.4, 3.7))
    ax1.plot(xs, ws, "o-", color=C_OPT, linewidth=1.8, markersize=5, label="Objective $W^*$")
    ax1.set_xlabel(xlabel)
    ax1.set_ylabel("Objective $W^*$", color=C_OPT)
    ax1.tick_params(axis="y", labelcolor=C_OPT)
    ax1.grid(alpha=0.25, linestyle="--")
    ax1.set_ylim(0, max(ws) * 1.12 or 1)          # 纵轴自 0 起 + 顶部 12% 余量

    ax2 = ax1.twinx()
    ax2.plot(xs, ww, "s--", color=C_ACC, linewidth=1.5, markersize=4)
    ax2.set_ylabel("Total waiting (min)", color=C_ACC)
    ax2.tick_params(axis="y", labelcolor=C_ACC)
    ax2.set_ylim(0, max(ww) * 1.12 or 1)

    if gname in XTICK_EN:                          # 类别型横轴
        m = XTICK_EN[gname]
        ax1.set_xticks(xs)
        ax1.set_xticklabels([m.get(int(round(v)), f"{v:g}") for v in xs])

    if phase_label:
        title = f"{title}  ({phase_label})"
    ax1.set_title(title, fontsize=10.5)
    return save(fig, stem)


def all_sweep_figs() -> list[dict]:
    """coarse → fig_01..08；fine → fig_09..12。编号与中文版严格对应。"""
    out, n = [], 1
    for phase, order, label, prefix in (("coarse", COARSE_ORDER, "30 heats", "coarse"),
                                        ("fine", FINE_ORDER, "75 heats", "fine")):
        df = load_sweep(phase)
        for gname in order:
            short = gname.split("_", 1)[1]
            slug = {"行车速度": "crane_speed", "安全间距": "safety_gap",
                    "段时长缩放": "seg_scale", "LF_PROC": "lf_proc",
                    "CAST": "cast", "车队规模": "fleet_size",
                    "150T参与": "150t_participation", "超窗权重": "tardiness_weight"}[short]
            stem = f"fig_{n:02d}_{prefix}_{slug}" if phase == "fine" else f"fig_{n:02d}_{slug}"
            p = plot_group(df, gname, n, stem, label)
            if p:
                out.append({"no": f"{n:02d}", "file": p.name,
                            "what": GROUP_EN[gname][0], "phase": label})
                n += 1
    return out


# --------------------------------------------------------------------------- #
# 基线对比图
# --------------------------------------------------------------------------- #
def load_all():
    b = pd.read_csv(BASE / "baseline_heat.csv")
    o = pd.read_csv(ROOT / "output" / "2026-10-11_cjl_v2" / "schedule_crane.csv")
    o["wait"] = o["start_min"] - o["ready_min"]
    sm = json.loads((BASE / "baseline_summary.json").read_text(encoding="utf-8"))
    return b, o, sm


def load_positions() -> dict:
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("c1mod", ROOT / "code_01_ladle_scheduling_solver_v3.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["c1mod"] = m
    spec.loader.exec_module(m)
    return dict(m.STATION_M)


def fig13_seg_compare(b, o) -> Path:
    b = b[~b["b_inverted"].astype(bool)]
    bs = [b[b.segment == s]["wait_B"].dropna().mean() for s in ORDER]
    os_ = [o[o.segment == s]["wait"].mean() for s in ORDER]
    x = range(len(ORDER))
    fig, ax = plt.subplots(figsize=(8.4, 4.2))
    w = 0.38
    ax.bar([i - w / 2 for i in x], bs, w, label="As-built plan (measured)", color=C_BASE)
    ax.bar([i + w / 2 for i in x], os_, w, label="Optimised schedule", color=C_OPT)
    for i, (v1, v2) in enumerate(zip(bs, os_)):
        ax.text(i - w / 2, v1 + 0.3, f"{v1:.1f}", ha="center", fontsize=8.5, color="#2c3e50")
        ax.text(i + w / 2, v2 + 0.3, f"{v2:.1f}", ha="center", fontsize=8.5, color=C_OPT)
        if v1 > 0:
            ax.text(i, max(v1, v2) + 1.5, f"−{(v1 - v2) / v1 * 100:.0f}%", ha="center",
                    fontsize=9, color="#1e6b3a", fontweight="bold")
    ax.set_xticks(list(x))
    ax.set_xticklabels([SEG_EN[s] for s in ORDER], fontsize=9)
    ax.set_ylabel("Mean waiting per transfer (min)")
    ax.set_title("Waiting by transfer segment: as-built plan vs optimised schedule "
                 "(main line, 2026-10-11)", fontsize=10.5)
    ax.set_ylim(0, max(max(bs), max(os_)) * 1.22)
    ax.legend(frameon=False, fontsize=9, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.13))
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_13_seg_wait_compare")


def fig14_per_heat(b, o) -> Path:
    b = b[~b["b_inverted"].astype(bool)]
    gb = b[b.segment.isin(ORDER)].groupby("heat_id")["wait_B"]
    bb = gb.apply(lambda s: s.dropna().sum())[gb.apply(lambda s: s.notna().any())]
    oo = o[o.segment.isin(ORDER)].groupby("heat_id")["wait"].sum()
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    bp = ax.boxplot([bb.values, oo.values], patch_artist=True, widths=0.45, showmeans=True)
    ax.set_xticks([1, 2])
    ax.set_xticklabels(["As-built plan (measured)", "Optimised schedule"])
    for patch, c in zip(bp["boxes"], (C_BASE, C_OPT)):
        patch.set_facecolor(c)
        patch.set_alpha(0.35)
    ax.scatter([1] * len(bb), bb.values, s=14, color=C_BASE, alpha=0.55, zorder=3)
    ax.scatter([2] * len(oo), oo.values, s=14, color=C_OPT, alpha=0.55, zorder=3)
    ax.set_ylabel("Main-line waiting per heat (min)")
    ax.set_title(f"Waiting per heat: median {bb.median():.0f} → {oo.median():.0f} min, "
                 f"mean {bb.mean():.1f} → {oo.mean():.1f} min", fontsize=10.5)
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_14_per_heat_wait")


def cast_delays():
    base = pd.read_csv(BASE / "cast_delay.csv")
    o = pd.read_csv(ROOT / "output" / "2026-10-11_cjl_v2" / "schedule_crane.csv")
    dl = (o[o["destination"].astype(str).str.startswith("CC")]
          .groupby("heat_id")["deadline_min"].min().rename("plan_min").reset_index())
    fac = pd.read_csv(ROOT / "output" / "2026-10-11_cjl_v2" / "schedule_facility.csv")
    cast = fac[fac["kind"] == "CAST"][["heat_id", "start_min"]]
    opt = cast.merge(dl, on="heat_id").assign(delay=lambda d: d["start_min"] - d["plan_min"])
    return base, opt


def fig15_delay_dist(base, opt) -> Path:
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    bins = range(-15, 75, 5)
    ax.hist(base["delay"].clip(-15, 70), bins=bins, alpha=0.55, color=C_BASE,
            label=f"As-built (late {int((base['delay'] > 0).sum())}/{len(base)} heats)")
    ax.hist(opt["delay"].clip(-15, 70), bins=bins, alpha=0.55, color=C_OPT,
            label=f"Optimised (late {int((opt['delay'] > 0).sum())}/{len(opt)} heats)")
    ax.axvline(0, color="#1e6b3a", linestyle="--", linewidth=1.2)
    ax.text(0.6, ax.get_ylim()[1] * 0.92, "Planned start", fontsize=8.5, color="#1e6b3a")
    ax.set_xlabel("Casting-start deviation (min; negative = early)")
    ax.set_ylabel("Number of heats")
    n_early = int((opt["delay"] < -5).sum())
    ax.set_title("Casting-start deviation: late heats 84% → 21%\n"
                 f"({n_early} optimised heats start >5 min early; the model does not forbid early starts)",
                 fontsize=10)
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_15_cast_delay_hist")


def fig16_plan_vs_actual(base) -> Path:
    x = base["plan_min"]
    y = base["delay"]
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    ax.scatter(x, y, s=22, color=C_ACC, alpha=0.75, edgecolors="white", linewidths=0.5, zorder=3)
    ax.axhline(0, color="#1e6b3a", linestyle="--", linewidth=1.2, label="On time")
    ax.axhline(y.median(), color=C_OPT, linestyle=":", linewidth=1.4,
               label=f"Median +{y.median():.1f} min")
    ax.fill_between([x.min(), x.max()], 0, y.median(), color=C_OPT, alpha=0.06)
    ax.set_xlabel("Planned casting start (hh:mm)")
    ax.set_ylabel("Measured − planned (min)")
    ax.set_title(f"Deviation by time of day: {int((y > 0).sum())}/{len(y)} heats late, "
                 f"median +{y.median():.1f} min", fontsize=10.5)
    ticks = list(range(0, int(x.max()) + 1, 240))
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{int(t) // 60:02d}:{int(t) % 60:02d}" for t in ticks], fontsize=8)
    ax.grid(alpha=0.22, linestyle="--")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_16_cast_delay_vs_time")


def fig17_util(o) -> Path:
    o = o.copy()
    o["dur"] = o["end_min"] - o["start_min"]
    span = o["end_min"].max() - o["start_min"].min()
    use = o.groupby("crane")["dur"].sum() / span * 100
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    bars = ax.barh([f"Crane {int(k)}" for k in use.index], use.values, color=C_ACC, height=0.5)
    for b_, v in zip(bars, use.values):
        ax.text(v + 1, b_.get_y() + b_.get_height() / 2, f"{v:.0f}%", va="center", fontsize=9.5)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Occupancy (task time ÷ schedule span)")
    ax.set_title("Occupancy of the three 450-t cranes: all below 45%, cranes are not the bottleneck",
                 fontsize=10)
    ax.grid(axis="x", alpha=0.25, linestyle="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_17_crane_utilization")


def _clock_axis(ax, lo: float, hi: float, step: int = 240) -> None:
    ticks = list(range(int(lo // step * step), int(hi) + 1, step))
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{int(t) // 60:02d}:{int(t) % 60:02d}" for t in ticks], fontsize=8)
    ax.set_xlim(lo, hi)


def fig18_gantt_crane(o) -> Path:
    order = [3, 4, 5]
    ypos = {c: i for i, c in enumerate(order)}

    def draw(ax, d, subtitle: str) -> None:
        for seg, (color, label) in SEG_STYLE.items():
            ds = d[d["segment"] == seg]
            if ds.empty:
                continue
            ax.barh([ypos[c] for c in ds["crane"]], ds["end_min"] - ds["start_min"],
                    left=ds["start_min"], height=0.55, color=color, label=label,
                    edgecolor="white", linewidth=0.3, zorder=3)
        ax.set_yticks(list(range(len(order))))
        ax.set_yticklabels([f"Crane {c} (450 t)" for c in order], fontsize=8.5)
        ax.invert_yaxis()
        ax.set_title(subtitle, fontsize=9.5, loc="left", pad=5, color="#14324a")
        ax.grid(axis="x", alpha=0.25, linestyle="--", zorder=0)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.2, 6.1),
                                   gridspec_kw={"height_ratios": [1.0, 1.75]})
    draw(ax1, o, "(a) Full day: %d transfers (time axis starts 00:00 on 11 Oct; "
                 "beyond 24:00 is the next morning)" % len(o))
    _clock_axis(ax1, 0, 1680, 240)

    lo, hi = 480, 720
    sub = o[(o["start_min"] < hi) & (o["end_min"] > lo)]
    draw(ax2, sub, "(b) Zoom on 08:00–12:00: individual transfers and the gaps between them")
    _clock_axis(ax2, lo, hi, 60)

    h, l = ax2.get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=8, ncol=4, loc="lower center",
               bbox_to_anchor=(0.5, -0.085), columnspacing=1.3, handlelength=1.3)
    fig.suptitle("Crane schedule: three 450-t cranes carry every transfer; "
                 "cranes 1 and 2 (150 t) are idle", fontsize=10.5, color="#14324a", y=0.985)
    return save(fig, "fig_18_gantt_crane")


def fig19_gantt_facility(f, pos: dict) -> Path:
    rows = ["LF1", "LF3", "RH1", "RH2", "CC1", "CC2", "CC3"]
    ypos = {s: i for i, s in enumerate(rows)}
    label = {s: f"{s} ({pos[s]:.0f} m)" for s in rows}
    fig, ax = plt.subplots(figsize=(9.2, 3.9))
    for kind, color in KIND_STYLE.items():
        d = f[(f["kind"] == kind) & (f["station"].isin(rows))]
        if d.empty:
            continue
        ax.barh([ypos[s] for s in d["station"]], d["end_min"] - d["start_min"],
                left=d["start_min"], height=0.52, color=color,
                label={"LF": "LF refining", "RH": "RH degassing", "CAST": "Casting"}[kind],
                edgecolor="white", linewidth=0.25, zorder=3)
    ax.set_yticks(list(range(len(rows))))
    ax.set_yticklabels([label[s] for s in rows], fontsize=9)
    ax.invert_yaxis()
    _clock_axis(ax, 0, 1680, 240)
    ax.set_xlabel("Time (from 00:00 on 2026-10-11; runs past midnight)")
    ax.set_title("Facility occupancy: intervals on the same station never overlap "
                 "(direct evidence that NoOverlap holds)", fontsize=10.5)
    ax.legend(frameon=False, fontsize=8.5, ncol=3, loc="upper center",
              bbox_to_anchor=(0.5, -0.18))
    ax.grid(axis="x", alpha=0.25, linestyle="--", zorder=0)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_19_gantt_facility")


def fig20_track_layout(pos: dict) -> Path:
    from matplotlib.patches import Rectangle
    # 带圈数字 ①②… 在 Times New Roman 里无字形，本图临时切到 DejaVu Sans（有该字形）
    old = list(plt.rcParams["font.sans-serif"])
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans"] + [f for f in old if f != "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(9.0, 3.4))
    ax.set_xlim(-24, 286)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.plot([0, 260], [0.50, 0.50], color="#3a4a56", lw=3.0, solid_capstyle="round", zorder=1)
    ax.text(-14, 0.50, "W", ha="center", va="center", fontsize=9.5, color="#3a4a56")
    ax.text(274, 0.50, "E", ha="center", va="center", fontsize=9.5, color="#3a4a56")

    drawn = {"①": 0.0, "②": 18.0, "③": 30.0, "④": 40.0, "⑤": 55.0,
             "⑥": 95.0, "⑦": 110.0, "⑧": 200.0, "⑨": 250.0}
    up = True
    for c, x in drawn.items():
        ax.plot([x, x], [0.50, 0.58], color="#6b7b87", lw=0.9, zorder=2)
        dy = 0.66 if up else 0.62
        ax.text(x, dy, c, ha="center", va="center", fontsize=8.5, color="#1b3a52")
        up = not up
    legend_txt = ("① BOF area 0–60 m    ② Slag yard 8 / repair 15–27    ③ LF3 30    "
                  "④ CC1 40    ⑤ RH2 55\n⑥ CC2 95    ⑦ RH1 110    ⑧ LF1 200    ⑨ CC3 250")
    ax.text(132, 0.78, legend_txt, ha="center", va="center", fontsize=7.6,
            color="#41586e", linespacing=1.7)

    for crane, cap, x0, filled in ((2, 150, 0, False), (3, 450, 60, True),
                                   (4, 450, 120, True), (5, 450, 180, True),
                                   (1, 150, 240, False)):
        ax.add_patch(Rectangle((x0 - 11, 0.30), 22, 0.15, zorder=4,
                               fc="#2471a3" if filled else "white",
                               ec="#2471a3" if filled else "#7f8c8d", lw=1.1,
                               hatch="" if filled else "///"))
        ax.text(x0, 0.375, f"{crane}#", ha="center", va="center", fontsize=9,
                color="white" if filled else "#41586e", zorder=5)
        ax.text(x0, 0.245, f"{cap}T", ha="center", va="center", fontsize=7.5,
                color="#5b6b77")

    ax.annotate("Order is fixed: cranes cannot overtake, so their relative sequence is locked",
                xy=(150, 0.50), xytext=(150, 0.10), ha="center", fontsize=8.5,
                color="#8a4b1e",
                arrowprops=dict(arrowstyle="-|>", color="#b06a2c", lw=0.9,
                                connectionstyle="arc3,rad=0.0"))
    ax.text(-8, 0.93, "Track layout and crane positions (west→east: 2# → 3# → 4# → 5# → 1#)",
            fontsize=10.5, color="#1b3a52")
    ax.text(-8, 0.02, "Note: the relative order of cranes 3# and 4# is ambiguous in the layout drawing; "
                      "the yard coordinates are assumed values pending field confirmation.",
            fontsize=7.0, color="#7f8c8d")
    p = save(fig, "fig_20_track_layout")
    plt.rcParams["font.sans-serif"] = old            # 复原，勿影响后续图
    return p


def fig21_pipeline() -> Path:
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(8.8, 5.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    def box(x, y, w, h, title, sub="", fc="#eef4f9", ec="#5b8db8", subsize=7.8):
        ax.add_patch(FancyBboxPatch((x, y), w, h,
                                    boxstyle="round,pad=0.006,rounding_size=0.014",
                                    fc=fc, ec=ec, lw=0.9, zorder=3))
        ax.text(x + w / 2, y + h * 0.70, title, ha="center", va="center",
                fontsize=10, fontweight="bold", color="#14324a", zorder=4)
        if sub:
            ax.text(x + w / 2, y + h * 0.33, sub, ha="center", va="center",
                    fontsize=subsize, color="#41586e", linespacing=1.6, zorder=4)

    def arrow(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), zorder=2,
                    arrowprops=dict(arrowstyle="-|>", color="#6b7b87", lw=1.1,
                                    shrinkA=0, shrinkB=0))

    box(0.02, 0.56, 0.20, 0.37, "Input", "BOF schedule (76 heats)\n"
        "process records (72 heats)\nstation coordinates", fc="#f4f1ea", ec="#a08b6a", subsize=8.2)
    box(0.30, 0.81, 0.40, 0.12, "L1 Task generation", "Schedule + coordinates → five transfers per heat")
    box(0.30, 0.645, 0.40, 0.12, "L2 Time-window tightening", "Back-propagate calibrated durations to ready/deadline bounds")
    box(0.30, 0.48, 0.40, 0.12, "L3 EDF warm start", "Earliest-deadline-first seed for CP-SAT")
    box(0.30, 0.265, 0.40, 0.17, "L4 CP-SAT solve",
        "crane exclusion · facility NoOverlap · cast-link η · soft windows\n"
        "lexicographic (W, R) encoded as W·(H+1)+R, one solve", fc="#fdf0ee", ec="#c0392b")
    box(0.30, 0.10, 0.40, 0.12, "L5 Independent audit", "Re-reads the schedule only; decoupled from the solver")
    box(0.78, 0.09, 0.20, 0.38, "Output", "schedule_crane.csv\n"
        "schedule_facility.csv\nsummary.json", fc="#eef7f1", ec="#5a9e72", subsize=8.0)

    arrow(0.22, 0.87, 0.30, 0.87)
    for y1 in (0.81, 0.645, 0.48, 0.265):
        arrow(0.50, y1, 0.50, y1 - 0.045)
    arrow(0.70, 0.16, 0.78, 0.16)
    ax.text(-0.02, 0.955, "Solution pipeline: from the planning table to an auditable schedule",
            fontsize=10.5, color="#14324a")
    return save(fig, "fig_21_solver_pipeline")



# --------------------------------------------------------------------------- #
# 场景 2 / 3 三张图
# --------------------------------------------------------------------------- #
def _load_module(path: Path, name: str):
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def fig22_travel_gear() -> Path:
    """行程时间随距离与档位的变化：加速度吃掉短距离，档位只在长距离上兑现。"""
    c1 = _load_module(ROOT / "code_01_ladle_scheduling_solver_v3.py", "c1fig")
    c4 = _load_module(ROOT / "code_05_scenario2_kinematics_stochastic_v1.py", "c4fig")
    zones = c4.zone_bounds(c1)
    xs = list(range(2, 261, 2))
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    colors = {30: "#a9b0b3", 60: "#2471a3", 90: "#1f6fa8", 120: "#c0392b"}
    for g in c4.GEARS:
        ys = [c4.kinematic_minutes(x, 0.0, g, zones, c4.ZONE_CAP) for x in xs]
        ax.plot(xs, ys, color=colors[g], lw=1.8, label=f"gear {g} m/min")
    ax.plot(xs, [x / 60.0 for x in xs], color="#34495e", lw=1.4, ls="--",
            label="constant 60 m/min (Scenario 1)")
    ax.set_xlabel("Travel distance (m)")
    ax.set_ylabel("Travel time (min)")
    ax.set_title("Kinematic travel time: on a 260 m runway the thirteen yielding zones set the pace,\n"
                 "not the gear setting", fontsize=9.0)
    ax.set_xlim(0, 260)
    ax.set_ylim(0, None)
    ax.grid(alpha=0.25, lw=0.6)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    return save(fig, "fig_22_travel_gear")


def fig23_mc_hist() -> Path:
    """随机时长下全天目标的经验分布：多数日子仍守住计划，少数日子尾巴很长。"""
    df = pd.read_csv(ROOT / "_scenario2" / "mc_samples.csv")
    sm = json.loads((ROOT / "_scenario2" / "mc_summary.json").read_text(encoding="utf-8"))
    w = np.sort(df["W"].dropna().values)
    n = len(w)
    y = np.arange(1, n + 1) / n
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    ax.step(w, y, where="post", color=C_ACC, lw=1.8, label="empirical CDF over sampled days")
    base = sm["baseline"]["W"]
    ax.axvline(base, color=C_OPT, lw=1.6, label=f"deterministic optimum  {base:,}")
    ax.axhline(0.9, color="#b9770e", lw=1.0, ls="--")
    ax.annotate(f"P90 = {sm['W']['p90']:,.0f}", xy=(sm["W"]["p90"], 0.9),
                xytext=(sm["W"]["p90"] * 1.08, 0.78), fontsize=8, color="#b9770e")
    ax.set_xscale("log")
    ax.set_xlabel("Objective $W$ under sampled durations (log scale)")
    ax.set_ylabel("Cumulative share of sampled days")
    ax.set_ylim(0, 1.02)
    ax.set_title(f"{n} sampled days, 30 heats: {sm['tard']['zero_share']:.0%} of them still meet every "
                 f"casting start", fontsize=9.0)
    ax.grid(alpha=0.25, lw=0.6)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    return save(fig, "fig_23_mc_objective")


def fig24_repair() -> Path:
    """三种重排策略在行车故障下的等待代价（对三个触发时刻取均值）。"""
    df = pd.read_csv(ROOT / "_scenario3" / "repair_matrix.csv")
    df = df[(df["kind"] == "crane_fail") & df["solved"].astype(bool)].copy()
    df["tau"] = df["params"].map(lambda s: json.loads(s)["tau"])
    g = df.groupby(["tau", "strategy"])["d_wait"].mean().unstack()
    order = ["S1 right-shift", "S2 match-up", "S3 re-optimise"]
    colors = {"S1 right-shift": C_OPT, "S2 match-up": C_BASE, "S3 re-optimise": C_ACC}
    taus = sorted(g.index)
    w = 0.26
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    for i, st in enumerate(order):
        xs = [j + (i - 1) * w for j in range(len(taus))]
        ax.bar(xs, [max(g.loc[t, st], 0.5) for t in taus], width=w,
               color=colors[st], label=st)
    ax.set_yscale("log")
    ax.set_xticks(range(len(taus)))
    ax.set_xticklabels([f"{int(t)} min" for t in taus])
    ax.set_xlabel("Crane down-time $\\tau$")
    ax.set_ylabel("Extra waiting vs baseline (min, log scale)")
    ax.set_title("Repair strategy dominates repair budget: re-solving costs one to two orders\n"
                 "of magnitude less waiting than right-shifting", fontsize=9.0)
    ax.grid(axis="y", alpha=0.25, lw=0.6)
    ax.legend(frameon=False, fontsize=8)
    return save(fig, "fig_24_repair_strategies")


def write_index(sweep_rows: list[dict], base_rows: list[dict]) -> Path:
    L = ["# Figure index (fig_en/)", "",
         "All figures are script-generated and reproducible; none is hand-drawn or AI-generated.",
         "Each figure is written twice: `.pdf` (vector, for typesetting) and `.png` (300 dpi, for preview).", "",
         "## I. Sensitivity analysis — `code_04_figure_generator_english_v2.py`", "",
         "| No. | File | Content | Phase |", "|---|---|---|---|"]
    for r in sweep_rows:
        L.append(f"| {r['no']} | `{r['file']}.png` | {r['what']} | {r['phase']} |")
    L += ["", "## II. Baseline comparison, Gantt charts, schematics", "",
          "| No. | File | Content | Used in |", "|---|---|---|---|"]
    for r in base_rows:
        L.append(f"| {r['no']} | `{r['file']}.png` | {r['what']} | {r['use']} |")
    L += ["", "## Drawing conventions", "",
          "- y-axis always starts at zero, with 12% headroom (auto-scaling once turned a 0.1% change "
          "into a dramatic swing, contradicting the 'no effect' conclusion)",
          "- baseline grey-blue `#7f8c8d`, optimised red `#c0392b`",
          "- bitmap 300 dpi; vector PDF embeds TrueType (`pdf.fonttype=42`)",
          "- data source: `output/2026-10-11_cjl_v2/`, `_baseline/`, `_sweep/`"]
    p = FIG / "fig_index_en.md"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    font = setup_font()
    print("font:", font)

    sweep_rows = all_sweep_figs()
    print(f"sensitivity figures: {len(sweep_rows)}")

    b, o, sm = load_all()
    base_df, opt_df = cast_delays()
    fac = pd.read_csv(ROOT / "output" / "2026-10-11_cjl_v2" / "schedule_facility.csv")
    pos = load_positions()

    jobs = [
        (lambda: fig13_seg_compare(b, o), "Waiting by main-line segment (as-built vs optimised)", "Results — effectiveness"),
        (lambda: fig14_per_heat(b, o), "Waiting per heat (box plot)", "Results — effectiveness"),
        (lambda: fig15_delay_dist(base_df, opt_df), "Casting-start deviation histogram", "Results — punctuality"),
        (lambda: fig16_plan_vs_actual(base_df), "Casting-start deviation vs time of day", "Data — plan optimism"),
        (lambda: fig17_util(o), "Occupancy of the three 450-t cranes", "Results — crane utilisation"),
        (lambda: fig18_gantt_crane(o), "Crane Gantt chart (full day + morning peak)", "Results — schedule overview"),
        (lambda: fig19_gantt_facility(fac, pos), "Facility occupancy Gantt chart (seven stations)", "Results — NoOverlap evidence"),
        (lambda: fig20_track_layout(pos), "Track layout and crane order", "Problem description"),
        (lambda: fig21_pipeline(), "Solution pipeline (L1–L5)", "Algorithm"),
        (lambda: fig22_travel_gear(), "Kinematic travel time by gear", "Scenario 2 — kinematics"),
        (lambda: fig23_mc_hist(), "Objective distribution under sampled durations", "Scenario 2 — stochastic"),
        (lambda: fig24_repair(), "Repair strategies under crane failure", "Scenario 3 — disruption"),
    ]
    base_rows = []
    for i, (fn, what, use) in enumerate(jobs, start=13):
        p = fn()
        base_rows.append({"no": f"{i:02d}", "file": p.stem, "what": what, "use": use})
        print(f"  {p.name}  {p.stat().st_size // 1024} KB")

    idx = write_index(sweep_rows, base_rows)
    print("index:", idx)
    print(f"PNG {len(list(FIG.glob('*.png')))} / PDF {len(list(FIG.glob('*.pdf')))}")


if __name__ == "__main__":
    main()
