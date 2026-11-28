# -*- coding: utf-8 -*-
"""
code_03：出图。职责单一，不重复任何求解或统计逻辑。

1) 收编 code_02 已出的灵敏度图 → fig/fig_01~fig_12（重编号，避免 coarse/fine 撞号）
2) 从 model_02 的数据表出基线对比图 → fig_13~fig_17
3) 从排程明细出甘特图 → fig_18（行车视角）/ fig_19（设备视角）
4) 画结构示意图 → fig_20（轨道布置）/ fig_21（求解流程）
5) 生成 fig_index.md（图号/内容/来源/建议用途），交给写作手直接用

出图规范（v2 起）：
  - 每张图同时落两种格式：PNG（300 dpi，屏显与预览）+ PDF（矢量，排版与投稿）
  - 矢量格式才能保证缩放不糊；位图放大后会失真，投稿不要用
  - pdf.fonttype=42（TrueType 嵌入），避免 arXiv/期刊端字体缺失

用法：
  python code_03_figure_generator_chinese_v2.py              # 全部
  python code_03_figure_generator_chinese_v2.py --skip-copy  # 不收编灵敏度图，只画新增部分
"""
import argparse
import json
import re
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(r"D:\NewSoftware-EnglishOnly\MCM_Solver")
SWEEP = ROOT / "_sweep"
BASE = ROOT / "_baseline"
FIG = ROOT / "fig"

C_BASE = "#7f8c8d"      # 基线（灰蓝）
C_OPT = "#c0392b"       # 优化（红）
C_ACC = "#2471a3"       # 辅助（蓝）
NAME = {"BOF2LF": "转炉→LF", "BOF2RH": "转炉→RH", "LF2RH": "LF→RH",
        "LF2CC": "LF→铸机", "RH2CC": "RH→铸机", "CC2SLAG": "铸机→翻渣"}
ORDER = ["BOF2LF", "BOF2RH", "LF2RH", "LF2CC", "RH2CC", "CC2SLAG"]

# 甘特图配色：主线 6 段用蓝/红两族，空包回程 3 段用灰阶（与正文"主线 vs 回程"的划分一致）
SEG_STYLE = {
    "BOF2LF":   ("#1f6fa8", "转炉→LF（重罐）"),
    "BOF2RH":   ("#4e9ac9", "转炉→RH（重罐）"),
    "LF2RH":    ("#8abfdd", "LF→RH（重罐）"),
    "LF2CC":    ("#96322a", "LF→铸机（重罐）"),
    "RH2CC":    ("#d9736a", "RH→铸机（重罐）"),
    "CC2SLAG":  ("#6e7b7f", "铸机→翻渣（空包）"),
    "SLAG2REP": ("#a9b0b3", "翻渣→热修（空包）"),
    "REP2BOF":  ("#cfd4d6", "热修→转炉（空包）"),
}
KIND_STYLE = {"LF": "#2471a3", "RH": "#6c5b9e", "CAST": "#c0392b"}


def setup_cjk() -> str:
    for cand in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"):
        from matplotlib import font_manager as fm
        if cand == "DejaVu Sans" or any(cand in f.name for f in fm.fontManager.ttflist):
            plt.rcParams["font.sans-serif"] = [cand]
            break
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 300            # 位图备份用高分辨率
    plt.rcParams["pdf.fonttype"] = 42            # TrueType 嵌入，避免期刊端字体缺失
    plt.rcParams["ps.fonttype"] = 42
    return plt.rcParams["font.sans-serif"][0]


def save(fig, stem: str) -> Path:
    """统一出图出口：一次调用同时落位图与矢量两份。

    PNG 给预览与快速浏览，PDF 给排版与投稿——只有矢量在任意缩放下都不糊。
    返回 PNG 路径，作为该图在清单里的主键。
    """
    fig.tight_layout()
    png = FIG / f"{stem}.png"
    fig.savefig(png, bbox_inches="tight")
    fig.savefig(FIG / f"{stem}.pdf", bbox_inches="tight")
    plt.close(fig)
    return png


def collect_sweep(copy: bool = True) -> list[dict]:
    """扫描 code_02 的图，按 01..12 统一编号；copy=False 时只生成清单不复制。"""
    out = []
    seq = 1
    for stage, label in (("coarse", "30炉粗扫"), ("fine", "75炉精扫")):
        for p in sorted((SWEEP / stage).glob("fig_*.png")):
            stem = re.sub(r"^fig_\d+_", "", p.stem)      # 去掉原序号，只留 G1_行车速度
            dst = FIG / f"fig_{seq:02d}_{stage}_{stem}.png"
            if copy:
                shutil.copy2(p, dst)
                src_pdf = p.with_suffix(".pdf")          # 同步收编矢量版
                if src_pdf.exists():
                    shutil.copy2(src_pdf, dst.with_suffix(".pdf"))
            out.append({"no": f"{seq:02d}", "file": dst.name, "stage": label,
                        "what": stem.replace("_", " "),
                        "src": f"_sweep/{stage}/{p.name}"})
            seq += 1
    return out


def load_all():
    b = pd.read_csv(BASE / "baseline_heat.csv")
    o = pd.read_csv(ROOT / "output" / "2026-10-11_cjl_v2" / "schedule_crane.csv")
    o["wait"] = o["start_min"] - o["ready_min"]
    sm = json.loads((BASE / "baseline_summary.json").read_text(encoding="utf-8"))
    return b, o, sm


def load_positions() -> dict:
    """从 code_01 读站位坐标：项目里只保留这一份坐标真相源，避免两处不一致。"""
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("c1mod", ROOT / "code_01_ladle_scheduling_solver_v3.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["c1mod"] = m          # dataclass 装饰器要按 __module__ 回查模块，必须先注册
    spec.loader.exec_module(m)
    return dict(m.STATION_M)


def fig13_seg_compare(b, o) -> Path:
    b = b[~b["b_inverted"].astype(bool)]          # 剔除时间链倒挂记录
    bs = [b[b.segment == s]["wait_B"].dropna().mean() for s in ORDER]
    os_ = [o[o.segment == s]["wait"].mean() for s in ORDER]
    x = range(len(ORDER))
    fig, ax = plt.subplots(figsize=(8.4, 4.2))
    w = 0.38
    b1 = ax.bar([i - w/2 for i in x], bs, w, label="原计划（实测）", color=C_BASE)
    b2 = ax.bar([i + w/2 for i in x], os_, w, label="优化排程", color=C_OPT)
    for i, (v1, v2) in enumerate(zip(bs, os_)):
        ax.text(i - w/2, v1 + 0.3, f"{v1:.1f}", ha="center", fontsize=8.5, color="#2c3e50")
        ax.text(i + w/2, v2 + 0.3, f"{v2:.1f}", ha="center", fontsize=8.5, color=C_OPT)
        if v1 > 0:
            ax.text(i, max(v1, v2) + 1.5, f"−{(v1-v2)/v1*100:.0f}%", ha="center",
                    fontsize=9, color="#1e6b3a", fontweight="bold")
    ax.set_xticks(list(x))
    ax.set_xticklabels([NAME[s] for s in ORDER], fontsize=9)
    ax.set_ylabel("平均等待（分钟/段）")
    ax.set_title("逐段等待对比：原计划 vs 优化排程（主线 6 段，2026-10-11）", fontsize=11)
    ax.set_ylim(0, max(max(bs), max(os_)) * 1.22)
    ax.legend(frameon=False, fontsize=9, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.13))
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_13_基线_逐段等待对比")


def fig14_per_heat(b, o) -> Path:
    # 只统计至少有一段的炉，且剔除时间链倒挂记录（倒挂的等待被 clamp 成 0，会伪造"零等待炉"）
    b = b[~b["b_inverted"].astype(bool)]
    gb = b[b.segment.isin(ORDER)].groupby("heat_id")["wait_B"]
    bb = gb.apply(lambda s: s.dropna().sum())[gb.apply(lambda s: s.notna().any())]
    oo = o[o.segment.isin(ORDER)].groupby("heat_id")["wait"].sum()
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    bp = ax.boxplot([bb.values, oo.values], patch_artist=True, widths=0.45, showmeans=True)
    ax.set_xticks([1, 2])
    ax.set_xticklabels(["原计划（实测）", "优化排程"])
    for patch, c in zip(bp["boxes"], (C_BASE, C_OPT)):
        patch.set_facecolor(c); patch.set_alpha(0.35)
    ax.scatter([1]*len(bb), bb.values, s=14, color=C_BASE, alpha=0.55, zorder=3)
    ax.scatter([2]*len(oo), oo.values, s=14, color=C_OPT, alpha=0.55, zorder=3)
    ax.set_ylabel("每炉主线等待合计（分钟）")
    ax.set_title(f"每炉主线等待：中位 {bb.median():.0f} → {oo.median():.0f}，"
                 f"均值 {bb.mean():.1f} → {oo.mean():.1f} 分钟", fontsize=11)
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_14_基线_每炉等待分布")


def cast_delays():
    """基线：直接读 baseline.py 产出的逐炉对照表（唯一真相源）；
    优化：CAST 开始 − 同一计划开浇（计划开浇存在 schedule_crane 的 deadline 里）。"""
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
            label=f"原计划（晚 {int((base['delay']>0).sum())}/{len(base)} 炉）")
    ax.hist(opt["delay"].clip(-15, 70), bins=bins, alpha=0.55, color=C_OPT,
            label=f"优化（晚 {int((opt['delay']>0).sum())}/{len(opt)} 炉）")
    ax.axvline(0, color="#1e6b3a", linestyle="--", linewidth=1.2)
    ax.text(0.6, ax.get_ylim()[1]*0.92, "计划开浇时刻", fontsize=8.5, color="#1e6b3a")
    ax.set_xlabel("开浇延误（分钟，负值为提前）")
    ax.set_ylabel("炉数")
    n_early = int((opt["delay"] < -5).sum())
    ax.set_title(f"开浇时刻偏差：晚点 84% → 21%\n"
                 f"（优化解另有 {n_early} 炉提前 5 分钟以上开浇，模型未约束「不得早于计划」）",
                 fontsize=10.5)
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", alpha=0.25, linestyle="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_15_基线_开浇延误分布")


def fig16_plan_vs_actual(base) -> Path:
    """残差散点：横轴计划时段、纵轴偏差。比"计划 vs 实测"对角线图更看得清 10 分钟量级的偏移。"""
    x = base["plan_min"]
    y = base["delay"]
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    ax.scatter(x, y, s=22, color=C_ACC, alpha=0.75, edgecolors="white", linewidths=0.5, zorder=3)
    ax.axhline(0, color="#1e6b3a", linestyle="--", linewidth=1.2, label="准点")
    ax.axhline(y.median(), color=C_OPT, linestyle=":", linewidth=1.4,
               label=f"中位 +{y.median():.1f} 分钟")
    ax.fill_between([x.min(), x.max()], 0, y.median(), color=C_OPT, alpha=0.06)
    ax.set_xlabel("计划开浇时刻（时:分）")
    ax.set_ylabel("实测 − 计划（分钟）")
    ax.set_title(f"开浇偏差随时段分布：{int((y>0).sum())}/{len(y)} 炉偏晚，"
                 f"中位 +{y.median():.1f} 分钟", fontsize=11)
    ticks = list(range(0, int(x.max()) + 1, 240))
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{int(t)//60:02d}:{int(t)%60:02d}" for t in ticks], fontsize=8)
    ax.grid(alpha=0.22, linestyle="--")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_16_基线_开浇偏差随时段")


def fig17_util(o) -> Path:
    o = o.copy()
    o["dur"] = o["end_min"] - o["start_min"]
    span = o["end_min"].max() - o["start_min"].min()
    use = o.groupby("crane")["dur"].sum() / span * 100
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    bars = ax.barh([f"{int(k)}# 行车" for k in use.index], use.values, color=C_ACC, height=0.5)
    for b_, v in zip(bars, use.values):
        ax.text(v + 1, b_.get_y() + b_.get_height()/2, f"{v:.0f}%", va="center", fontsize=9.5)
    ax.set_xlim(0, 100)
    ax.set_xlabel("占用率（任务时长 ÷ 排程跨度）")
    ax.set_title("三台 450T 行车占用率：均不足 45%，行车非瓶颈", fontsize=11)
    ax.grid(axis="x", alpha=0.25, linestyle="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_17_基线_行车利用率")


def _clock_axis(ax, lo: float, hi: float, step: int = 240) -> None:
    """把"当日 0 分钟起"的刻度换成 时:分（跨夜顺延为 24:00 以上）。"""
    ticks = list(range(int(lo // step * step), int(hi) + 1, step))
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{int(t)//60:02d}:{int(t)%60:02d}" for t in ticks], fontsize=8)
    ax.set_xlim(lo, hi)


def fig18_gantt_crane(o) -> Path:
    """行车甘特：上排全日概览看分布与密度，下排放早班高峰看单次吊运。

    单画全日版时，6 分钟的任务在 27 小时跨度上只有 3 像素宽，形同一片竖线，
    看不出"一次吊运"；放大窗是让甘特图真正可读的必要处理。
    """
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
        ax.set_yticklabels([f"{c}# 450T" for c in order], fontsize=8.5)
        ax.invert_yaxis()
        ax.set_title(subtitle, fontsize=9.5, loc="left", pad=5, color="#14324a")
        ax.grid(axis="x", alpha=0.25, linestyle="--", zorder=0)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.2, 6.1),
                                   gridspec_kw={"height_ratios": [1.0, 1.75]})
    draw(ax1, o, "(a) 全日概览：共 %d 次吊运（横轴自 10-11 00:00 起算，24:00 以后为次日凌晨）" % len(o))
    _clock_axis(ax1, 0, 1680, 240)

    lo, hi = 480, 720                      # 08:00–12:00 早班高峰
    sub = o[(o["start_min"] < hi) & (o["end_min"] > lo)]
    draw(ax2, sub, "(b) 放大 08:00–12:00，可见单次吊运的交接与间隔")
    _clock_axis(ax2, lo, hi, 60)

    h, l = ax2.get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=8, ncol=4, loc="lower center",
               bbox_to_anchor=(0.5, -0.085), columnspacing=1.3, handlelength=1.3)
    fig.suptitle("行车排程甘特：三台 450T 车承担全部吊运，1#/2#（150T）未参与钢包周转",
                 fontsize=11, color="#14324a", y=0.985)
    return save(fig, "fig_18_甘特_行车视角")


def fig19_gantt_facility(f, pos: dict) -> Path:
    """设备占用甘特：同一站位内横条互不重叠，即可视化 NoOverlap 约束生效。"""
    rows = ["LF1", "LF3", "RH1", "RH2", "CC1", "CC2", "CC3"]
    ypos = {s: i for i, s in enumerate(rows)}
    label = {s: f"{s}（{pos[s]:.0f} m）" for s in rows}
    fig, ax = plt.subplots(figsize=(9.2, 3.9))
    for kind, color in KIND_STYLE.items():
        d = f[(f["kind"] == kind) & (f["station"].isin(rows))]
        if d.empty:
            continue
        ax.barh([ypos[s] for s in d["station"]], d["end_min"] - d["start_min"],
                left=d["start_min"], height=0.52, color=color,
                label={"LF": "LF 精炼", "RH": "RH 真空", "CAST": "铸机浇铸"}[kind],
                edgecolor="white", linewidth=0.25, zorder=3)
    ax.set_yticks(list(range(len(rows))))
    ax.set_yticklabels([label[s] for s in rows], fontsize=9)
    ax.invert_yaxis()
    _clock_axis(ax, 0, 1680, 240)
    ax.set_xlabel("时刻（2026-10-11 起算，跨夜顺延）")
    ax.set_title("设备占用甘特：同一站位内的横条互不重叠（NoOverlap 约束的直接证据）",
                 fontsize=11)
    ax.legend(frameon=False, fontsize=8.5, ncol=3, loc="upper center",
              bbox_to_anchor=(0.5, -0.18))
    ax.grid(axis="x", alpha=0.25, linestyle="--", zorder=0)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return save(fig, "fig_19_甘特_设备视角")


def fig20_track_layout(pos: dict) -> Path:
    """轨道与站位布置示意：五台车共一条轨道，不可跨越故次序恒定。"""
    from matplotlib.patches import Rectangle
    fig, ax = plt.subplots(figsize=(9.0, 3.4))
    ax.set_xlim(-24, 286)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.plot([0, 260], [0.50, 0.50], color="#3a4a56", lw=3.0, solid_capstyle="round", zorder=1)
    ax.text(-14, 0.50, "西", ha="center", va="center", fontsize=9.5, color="#3a4a56")
    ax.text(274, 0.50, "东", ha="center", va="center", fontsize=9.5, color="#3a4a56")

    # 站位序号（图上只标编号，对照表放图内上方，避免 0–60 m 密集区标签互相压字）
    drawn = {"①": 0.0, "②": 18.0, "③": 30.0, "④": 40.0, "⑤": 55.0,
             "⑥": 95.0, "⑦": 110.0, "⑧": 200.0, "⑨": 250.0}
    up = True
    for c, x in drawn.items():
        ax.plot([x, x], [0.50, 0.58], color="#6b7b87", lw=0.9, zorder=2)
        dy = 0.66 if up else 0.62
        ax.text(x, dy, c, ha="center", va="center", fontsize=8.5, color="#1b3a52")
        up = not up
    legend_txt = ("① 转炉区 0–60 m　　② 整备区 SLAG 8 / 热修 15–27　　③ LF3 30　　"
                  "④ CC1 40　　⑤ RH2 55\n⑥ CC2 95　　⑦ RH1 110　　⑧ LF1 200　　⑨ CC3 250")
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

    ax.annotate("次序恒定：行车不可跨越，位置次序锁定",
                xy=(150, 0.50), xytext=(150, 0.10), ha="center", fontsize=8.5,
                color="#8a4b1e",
                arrowprops=dict(arrowstyle="-|>", color="#b06a2c", lw=0.9,
                                connectionstyle="arc3,rad=0.0"))
    ax.text(-8, 0.93, "轨道布置与行车位置（按题面图 1 西→东次序：2# → 3# → 4# → 5# → 1#）",
            fontsize=11, color="#1b3a52")
    ax.text(-8, 0.02, "注：3# 与 4# 的相对次序在图纸上仍有争议（见报告附录 B-1），此处按 3# 在西；"
                      "整备区坐标为假设值，待现场确认。", fontsize=7.2, color="#7f8c8d")
    return save(fig, "fig_20_示意_轨道布置")


def fig21_pipeline() -> Path:
    """求解流程示意：三个输入 → L1~L5 → 三份输出，L4 内标注四类约束。"""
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

    box(0.02, 0.56, 0.20, 0.37, "输入", "出钢计划表 76 炉\n工序时间信息 72 炉\n"
        "站位坐标与设备清单", fc="#f4f1ea", ec="#a08b6a", subsize=8.6)
    box(0.30, 0.81, 0.40, 0.12, "L1 任务生成", "计划表 + 坐标 → 每炉五段吊运任务")
    box(0.30, 0.645, 0.40, 0.12, "L2 时间窗压缩", "按标定段时长反推就绪时刻与截止时刻")
    box(0.30, 0.48, 0.40, 0.12, "L3 EDF 暖启动", "最早截止优先，给 CP-SAT 一个可行初始解")
    box(0.30, 0.265, 0.40, 0.17, "L4 CP-SAT 求解",
        "行车互斥 · 设备 NoOverlap · 连浇链 eta · 时间窗软约束\n"
        "字典序 (W, R) 写成单目标 W·(H+1)+R，避免两阶段重解", fc="#fdf0ee", ec="#c0392b")
    box(0.30, 0.10, 0.40, 0.12, "L5 独立校验", "重读结果复核冲突，与求解器解耦")
    box(0.78, 0.09, 0.20, 0.38, "输出", "schedule_crane.csv\n"
        "schedule_facility.csv\nsummary.json", fc="#eef7f1", ec="#5a9e72", subsize=8.2)

    arrow(0.22, 0.87, 0.30, 0.87)
    for y1 in (0.81, 0.645, 0.48, 0.265):
        arrow(0.50, y1, 0.50, y1 - 0.045)
    arrow(0.70, 0.16, 0.78, 0.16)
    ax.text(-0.02, 0.955, "求解流程：从计划表到排程结果，五步可独立复核",
            fontsize=11, color="#14324a")
    return save(fig, "fig_21_示意_求解流程")


def write_index(sweep_rows: list[dict], base_rows: list[dict]) -> Path:
    L = ["# 图库清单（fig/）", "",
         "全部图由脚本生成、可重跑复现：不手绘，也不用 AI 生成图。",
         "每张图同时落两种格式——`.pdf` 矢量（排版与投稿，任意缩放不糊）"
         "与 `.png` 300 dpi（预览）。", "",
         "## 一、灵敏度分析 —— `code_02_sensitivity_sweep_v2.py`", "",
         "| 图号 | 文件 | 内容 | 来源 | 建议用在 |", "|---|---|---|---|---|"]
    for r in sweep_rows:
        L.append(f"| {r['no']} | `{r['file']}` | {r['what']}（{r['stage']}） | `{r['src']}` | 论文 6.4–6.8 灵敏度分析 |")
    L += ["", "## 二、基线对比、甘特图与示意图 —— `code_03_figure_generator_chinese_v2.py`", "",
          "| 图号 | 文件 | 内容 | 建议用在 |", "|---|---|---|---|"]
    for r in base_rows:
        L.append(f"| {r['no']} | `{r['file']}` | {r['what']} | {r['use']} |")
    L += ["", "## 制图约定", "",
          "- 纵轴一律自 0 起（灵敏度图曾因自动缩放把 0.1% 的差异画成剧烈波动，已修）",
          "- 基线统一灰蓝 `#7f8c8d`、优化统一红 `#c0392b`；甘特图主线用蓝/红、空包回程用灰阶",
          "- 中文字体 Microsoft YaHei，负号关闭 unicode 替换",
          "- 位图 300 dpi；矢量 PDF 内嵌 TrueType（`pdf.fonttype=42`），期刊端不会缺字体",
          "- 示意图（fig_20 / fig_21）同样由脚本绘制：改坐标或改流程只改脚本，不重画",
          "- 甘特图与示意图的数据源均为 `output/2026-10-11_cjl_v2/` 与其对应的 `summary.json`"]
    p = FIG / "fig_index.md"
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    return p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-copy", action="store_true", help="跳过收编灵敏度图")
    args = ap.parse_args()
    FIG.mkdir(parents=True, exist_ok=True)
    font = setup_cjk()
    print("中文字体:", font)

    sweep_rows = collect_sweep(copy=not args.skip_copy)
    print(f"灵敏度图 {len(sweep_rows)} 张" + ("（仅清单，未复制）" if args.skip_copy else "（已收编）"))

    b, o, sm = load_all()
    base_df, opt_df = cast_delays()
    fac = pd.read_csv(ROOT / "output" / "2026-10-11_cjl_v2" / "schedule_facility.csv")
    pos = load_positions()

    jobs = [
        (lambda: fig13_seg_compare(b, o), "逐段等待对比（原计划 vs 优化）", "论文 7.1 有效性检验（核心图）"),
        (lambda: fig14_per_heat(b, o), "每炉主线等待分布（箱线图）", "论文 7.1 补充分布"),
        (lambda: fig15_delay_dist(base_df, opt_df), "开浇延误分布（双色直方图）", "论文 7.2 准点率"),
        (lambda: fig16_plan_vs_actual(base_df), "开浇偏差随时段（残差散点）", "论文 5.x 原计划偏乐观的直接证据"),
        (lambda: fig17_util(o), "三台 450T 行车占用率", "论文 6.5 行车非瓶颈的佐证"),
        (lambda: fig18_gantt_crane(o), "行车甘特图（全日概览 + 早班放大）", "论文 7.0 排程结果总览（建议作结果章首图）"),
        (lambda: fig19_gantt_facility(fac, pos), "设备占用甘特图（七站位）", "论文 7.1 NoOverlap 约束的直接证据"),
        (lambda: fig20_track_layout(pos), "轨道布置与车序示意", "论文 3.1 问题描述与基本假设"),
        (lambda: fig21_pipeline(), "求解流程示意（L1–L5）", "论文 4.0 模型求解框架"),
    ]
    base_rows = []
    for i, (fn, what, use) in enumerate(jobs, start=13):
        p = fn()
        base_rows.append({"no": f"{i:02d}", "file": p.name, "what": what, "use": use})
        pdf = FIG / f"{p.stem}.pdf"
        print(f"  {p.name}  {p.stat().st_size//1024} KB  + PDF {pdf.stat().st_size//1024 if pdf.exists() else 0} KB")

    idx = write_index(sweep_rows, base_rows)
    print("清单:", idx)
    print(f"PNG {len(list(FIG.glob('*.png')))} 张 / PDF {len(list(FIG.glob('*.pdf')))} 份")


if __name__ == "__main__":
    main()
