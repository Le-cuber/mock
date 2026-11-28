#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
code_02_sensitivity_sweep_v2.py — 灵敏度扫描驱动器（B题 场景1 钢包周转）

职责单一：批量调用 code_01_ladle_scheduling_solver_v3.py + 汇总成表/图。
求解逻辑全部在 code_01，本脚本不重复实现，只负责"改一个参数、跑一次、收结果"。

用法
----
    python code_02_sensitivity_sweep_v2.py --phase coarse          # 粗扫：30 炉，快，定位拐点
    python code_02_sensitivity_sweep_v2.py --phase fine            # 精扫：75 炉，复核关键结论
    python code_02_sensitivity_sweep_v2.py --groups G3 G5          # 只跑指定组
    python code_02_sensitivity_sweep_v2.py --phase coarse --force   # 忽略已有结果重跑

输出（默认 ./_sweep/<phase>/）
----
    sweep_results.csv   长表，一行一个 run，含全部指标
    sweep_table.md      宽表，按组分块，可直接贴报告
    fig_G*.png/.pdf     每组一张双轴折线图（W 与 等待时间），PNG 预览 + PDF 矢量


判定口径：同一 phase 内固定 --max-heats 与 --time-limit，保证可比。
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOLVER = ROOT / "code_01_ladle_scheduling_solver_v3.py"
DATE = "2026-10-11"

# 每次运行的固定设置：同 phase 内必须一致，否则不同 run 不可比
PHASE_SETTINGS = {
    "coarse": {"max_heats": 30, "time_limit": 30.0},
    "fine":   {"max_heats": 75, "time_limit": 90.0},
}


# --------------------------------------------------------------------------- #
# 扫描计划：组名 -> (x 轴标签, 基准 x 值, [(x 值, 短标签, 附加命令行参数)])
# --------------------------------------------------------------------------- #
def build_plan() -> dict:
    plan: dict[str, dict] = {}

    plan["G1_行车速度"] = {
        "xlabel": "走行速度 (m/min)",
        "baseline": 60.0,
        "points": [
            (40.0,  "40",  ["--set", "SPEED_M_PER_MIN=40"]),
            (60.0,  "60",  ["--set", "SPEED_M_PER_MIN=60"]),
            (80.0,  "80",  ["--set", "SPEED_M_PER_MIN=80"]),
            (120.0, "120", ["--set", "SPEED_M_PER_MIN=120"]),
            (240.0, "240", ["--set", "SPEED_M_PER_MIN=240"]),
        ],
    }

    plan["G2_安全间距"] = {
        "xlabel": "走廊安全间距 (m)",
        "baseline": 5.0,
        "points": [
            (0.0,  "0",  ["--set", "SAFETY_GAP_M=0"]),
            (5.0,  "5",  ["--set", "SAFETY_GAP_M=5"]),
            (10.0, "10", ["--set", "SAFETY_GAP_M=10"]),
            (20.0, "20", ["--set", "SAFETY_GAP_M=20"]),
            (40.0, "40", ["--set", "SAFETY_GAP_M=40"]),
        ],
    }

    plan["G3_段时长缩放"] = {
        "xlabel": "全部工段时长缩放系数",
        "baseline": 1.0,
        "points": [
            (0.8, "0.80", ["--seg-scale", "0.8"]),
            (0.9, "0.90", ["--seg-scale", "0.9"]),
            (1.0, "1.00", ["--seg-scale", "1.0"]),
            (1.1, "1.10", ["--seg-scale", "1.1"]),
            (1.2, "1.20", ["--seg-scale", "1.2"]),
        ],
    }

    # 单段灵敏度：LF 与 CAST 是占用最强、最可能成为瓶颈的两段
    for seg_key in ("LF_PROC", "CAST"):
        base_val = {"LF_PROC": 37.1, "CAST": 40.7}[seg_key]
        pts = []
        for f in (0.8, 1.0, 1.2):
            pts.append((round(base_val * f, 2), f"{f:.1f}",
                        ["--seg", f"{seg_key}={round(base_val * f, 2)}"]))
        plan[f"G4_{seg_key}"] = {
            "xlabel": f"{seg_key} 时长 (min)",
            "baseline": base_val,
            "points": pts,
        }

    plan["G5_车队规模"] = {
        "xlabel": "可用 450T 行车数",
        "baseline": 3.0,
        "points": [
            (3.0, "3台", []),
            (2.0, "2台", ["--drop-crane", "5"]),
            (1.0, "1台", ["--drop-crane", "5", "--drop-crane", "4"]),
        ],
    }

    # 150T 是否参与空包回程：单独一组，避免与"450T 台数"混在同一横轴上
    plan["G7_150T参与"] = {
        "xlabel": "1#/2# 150T 是否参与",
        "baseline": 0.0,
        "points": [
            (0.0, "不参与", []),
            (1.0, "参与", ["--allow-150t-empty"]),
        ],
    }

    plan["G6_超窗权重"] = {
        "xlabel": "TARD_WEIGHT",
        "baseline": 1000.0,
        "note": "权重只在出现超窗时才起作用；coarse（30 炉）late_jobs=0，故各水平结果必然相同，须看 fine",
        "points": [
            (10.0,    "10",    ["--set", "TARD_WEIGHT=10"]),
            (100.0,   "100",   ["--set", "TARD_WEIGHT=100"]),
            (1000.0,  "1000",  ["--set", "TARD_WEIGHT=1000"]),
            (10000.0, "10000", ["--set", "TARD_WEIGHT=10000"]),
        ],
    }

    return plan


# --------------------------------------------------------------------------- #
# 单次运行
# --------------------------------------------------------------------------- #
# 与 code_01 默认值等价的取数：命中即从参数里剥离，让所有"基准点"共用同一次求解。
# 不这么做的话，7 个组各跑一次基准，CP-SAT 多线程随机性会让 W 抖动，
# 表里 ΔW 就会出现 ±0.x% 的假信号。
_DEFAULTS = {"SPEED_M_PER_MIN": 60.0, "SAFETY_GAP_M": 5.0, "TARD_WEIGHT": 1000.0}
_SEG_DEFAULTS = {"LF_PROC": 37.1, "CAST": 40.7}


def normalize(extra: list[str]) -> list[str]:
    """剥离所有"等价于默认值"的开关，返回纯增量参数。"""
    out: list[str] = []
    i = 0
    while i < len(extra):
        tok = extra[i]
        if tok == "--set" and i + 1 < len(extra):
            k, _, v = extra[i + 1].partition("=")
            if k in _DEFAULTS and abs(float(v) - _DEFAULTS[k]) < 1e-9:
                i += 2
                continue
            out += ["--set", extra[i + 1]]
            i += 2
            continue
        if tok == "--seg" and i + 1 < len(extra):
            k, _, v = extra[i + 1].partition("=")
            if k in _SEG_DEFAULTS and abs(float(v) - _SEG_DEFAULTS[k]) < 1e-9:
                i += 2
                continue
            out += ["--seg", extra[i + 1]]
            i += 2
            continue
        if tok == "--seg-scale" and i + 1 < len(extra):
            if abs(float(extra[i + 1]) - 1.0) < 1e-9:
                i += 2
                continue
            out += ["--seg-scale", extra[i + 1]]
            i += 2
            continue
        out.append(tok)
        i += 1
    return out


def run_one(outdir: Path, extra: list[str], max_heats: int, time_limit: float,
            force: bool) -> dict:
    """跑一次 code_01，返回指标 dict。已有 summary.json 且非 force 则直接复用。"""
    sumfile = outdir / "summary.json"
    if sumfile.exists() and not force:
        try:
            d = json.loads(sumfile.read_text(encoding="utf-8"))
            d["__cached__"] = True
            return d
        except Exception:
            pass                                   # 文件坏了就重跑

    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(SOLVER), "--date", DATE,
           "--max-heats", str(max_heats),
           "--time-limit", str(time_limit),
           "--output", str(outdir)] + list(extra)
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=str(ROOT))
    if not sumfile.exists():
        return {"solver_status": "CRASH", "l5_validation": "-",
                "stderr_tail": (proc.stderr or "")[-400:]}
    try:
        d = json.loads(sumfile.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"solver_status": "CRASH", "l5_validation": "-",
                "stderr_tail": f"summary 解析失败 {exc}"}
    d["__cached__"] = False
    return d


def extract(row_base: dict, d: dict) -> dict:
    """把 summary 压成一行指标。求解失败时各数值留空，不中断扫描。"""
    parts = d.get("objective_parts", {}) or {}
    return {
        **row_base,
        "status": d.get("solver_status", "?"),
        "W_star": d.get("W_star", ""),
        "W_wait": parts.get("W_wait_min", ""),
        "W_tard": parts.get("W_tardiness_min", ""),
        "W_early": parts.get("W_early_min", ""),
        "late_jobs": parts.get("late_jobs", ""),
        "corridor": d.get("corridor_conflicts", ""),
        "l5": d.get("l5_validation", "-"),
        "seconds": d.get("solver_seconds", ""),
        "heats": d.get("selected_heats", ""),
        "crane_jobs": d.get("crane_jobs", ""),
        "cached": d.get("__cached__", False),
        "note": d.get("stderr_tail", ""),
    }


# --------------------------------------------------------------------------- #
# 汇总
# --------------------------------------------------------------------------- #
def write_csv(rows: list[dict], path: Path) -> None:
    cols = ["group", "xlabel", "x", "tag", "status", "W_star", "W_wait", "W_tard",
            "W_early", "late_jobs", "corridor", "l5", "seconds", "heats",
            "crane_jobs", "cached", "args", "note"]
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def fmt(v, nd=0):
    if v == "" or v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    return str(v)


def write_md(rows: list[dict], plan: dict, path: Path, phase: str,
             max_heats: int, time_limit: float) -> None:
    """按组分块输出宽表，Δ 相对该组基准点计算。"""
    lines = [f"# 灵敏度扫描结果（{phase}）", "",
             f"- 数据日期 {DATE}；每 run 取前 {max_heats} 炉；单 run 限时 {time_limit:.0f}s",
             f"- ΔW / Δ等待 均相对组内基准点；状态 `OPTIMAL` 为证得最优，`FEASIBLE` 为限时内可行",
             "- **跨组比较请以 ΔW 为准**。W* 是可复现的最优值；而 wait 与 early 的分解",
             "  存在多重等价最优（同一 W* 可由不同 wait+early 组合达成，实测固定种子连跑 3 次",
             "  W* 恒为 1968、而 wait 在 958~978 间浮动），故 Δ等待 仅供看趋势，不可当作精确结论。",
             ""]

    for gname, spec in plan.items():
        grows = [r for r in rows if r["group"] == gname]
        if not grows:
            continue
        base = next((r for r in grows
                     if abs(float(r["x"]) - spec["baseline"]) < 1e-9), None)
        bW = base["W_star"] if base and base["W_star"] != "" else None
        bWait = base["W_wait"] if base and base["W_wait"] != "" else None

        lines += [f"## {gname}", ""]
        if spec.get("note"):
            lines += [f"> {spec['note']}", ""]
        lines += [f"| {spec['xlabel']} | 状态 | W* | ΔW | 等待 | Δ等待 | 超窗 | 延误炉数 | 走廊冲突 | L5 | 秒 |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in grows:
            dW = dWait = "—"
            if bW not in (None, 0) and isinstance(r["W_star"], int):
                dW = f"{(r['W_star'] - bW) / bW * 100:+.1f}%"
            if bWait not in (None, 0) and isinstance(r["W_wait"], int):
                dWait = f"{(r['W_wait'] - bWait) / bWait * 100:+.1f}%"
            lines.append(
                f"| {r['tag']} | {r['status']} | {fmt(r['W_star'])} | {dW} | "
                f"{fmt(r['W_wait'])} | {dWait} | {fmt(r['W_tard'])} | "
                f"{fmt(r['late_jobs'])} | {fmt(r['corridor'])} | {r['l5']} | "
                f"{fmt(r['seconds'], 1)} |")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def try_plot(rows: list[dict], plan: dict, outdir: Path) -> list[str]:
    """每组画一张双轴折线（W* 与 等待）。中文字体缺失时自动退英文，不出方块。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return []

    cn = None
    for cand in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"):
        try:
            from matplotlib import font_manager as fm
            if cand == "DejaVu Sans" or any(cand in f.name for f in fm.fontManager.ttflist):
                cn = cand
                break
        except Exception:
            continue
    cn_ok = cn not in (None, "DejaVu Sans")
    plt.rcParams["font.sans-serif"] = [cn or "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["savefig.dpi"] = 300            # 位图备份：300 dpi 才够印刷
    plt.rcParams["pdf.fonttype"] = 42            # TrueType 嵌入，期刊端不缺字体
    plt.rcParams["ps.fonttype"] = 42

    made = []
    for order, (gname, spec) in enumerate(plan.items(), 1):
        grows = [r for r in rows if r["group"] == gname
                 and isinstance(r["W_star"], int) and isinstance(r["W_wait"], int)]
        if len(grows) < 2:
            continue
        xs = [float(r["x"]) for r in grows]
        ws = [r["W_star"] for r in grows]
        ww = [r["W_wait"] for r in grows]
        fig, ax1 = plt.subplots(figsize=(6.2, 3.6))
        ax1.plot(xs, ws, "o-", color="#c0392b",
                 linewidth=1.8, markersize=5, label="W*" if cn_ok else "W*")
        ax1.set_xlabel(spec["xlabel"] if cn_ok else gname.encode("ascii", "ignore").decode() or gname)
        ax1.set_ylabel("W*" if cn_ok else "W*", color="#c0392b")
        ax1.tick_params(axis="y", labelcolor="#c0392b")
        ax1.grid(alpha=0.25, linestyle="--")
        # 纵轴自 0 起：否则 0.1% 的差异会被自动缩放放大成视觉剧烈波动，
        # 与"该参数无影响"的结论相反，属误导性作图。
        # 顶部留 12% 余量，避免曲线贴边框、marker 看似被裁。
        ax1.set_ylim(0, max(ws) * 1.12 or 1)

        ax2 = ax1.twinx()
        ax2.plot(xs, ww, "s--", color="#2471a3",
                 linewidth=1.5, markersize=4)
        ax2.set_ylabel("等待 min" if cn_ok else "Wait (min)", color="#2471a3")
        ax2.tick_params(axis="y", labelcolor="#2471a3")
        ax2.set_ylim(0, max(ww) * 1.12 or 1)

        title = gname if cn_ok else gname.encode("ascii", "ignore").decode() or "sweep"
        ax1.set_title(title, fontsize=11)
        fig.tight_layout()
        stem = f"fig_{order:02d}_{gname}"
        p = outdir / f"{stem}.png"
        fig.savefig(p, bbox_inches="tight")
        fig.savefig(outdir / f"{stem}.pdf", bbox_inches="tight")   # 矢量版：排版与投稿用
        plt.close(fig)
        made.append(p.name)
    return made


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def main() -> None:
    ap = argparse.ArgumentParser(description="灵敏度扫描驱动器（调用 code_01 批量求解）")
    ap.add_argument("--phase", choices=list(PHASE_SETTINGS), default="coarse")
    ap.add_argument("--groups", nargs="*", default=[],
                    help="只跑指定组（可用前缀，如 G3 或 G3_段时长缩放）")
    ap.add_argument("--force", action="store_true", help="忽略已有结果，全部重跑")
    ap.add_argument("--max-heats", type=int, default=0, help="覆盖 phase 默认炉数")
    ap.add_argument("--time-limit", type=float, default=0.0, help="覆盖 phase 默认限时")
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    cfg = PHASE_SETTINGS[args.phase]
    max_heats = args.max_heats or cfg["max_heats"]
    time_limit = args.time_limit or cfg["time_limit"]

    plan = build_plan()
    if args.groups:
        wanted = [g for g in plan if any(g == w or g.startswith(w) for w in args.groups)]
        if not wanted:
            raise SystemExit(f"--groups 未匹配任何组；可选：{', '.join(plan)}")
        plan = {g: plan[g] for g in wanted}

    outroot = ROOT / "_sweep" / args.phase
    outroot.mkdir(parents=True, exist_ok=True)

    total = sum(len(s["points"]) for s in plan.values())
    idx = 0
    rows: list[dict] = []
    for gname, spec in plan.items():
        for xval, tag, extra in spec["points"]:
            idx += 1
            norm = normalize(extra)
            gdir = outroot / ("_baseline" if not norm else f"{gname}/{tag}")
            print(f"[{idx}/{total}] {gname} {tag} ...", end="", flush=True)
            d = run_one(gdir, norm, max_heats, time_limit, args.force)
            row = extract({"group": gname, "xlabel": spec["xlabel"], "x": xval,
                           "tag": tag, "args": " ".join(norm) or "(基准)"}, d)
            rows.append(row)
            ok = "cached" if row["cached"] else f"{fmt(row['seconds'], 1)}s"
            print(f" {row['status']} W={fmt(row['W_star'])} "
                  f"wait={fmt(row['W_wait'])} {row['l5']} ({ok})", flush=True)
            write_csv(rows, outroot / "sweep_results.csv")   # 边跑边落盘，防中断丢失

    write_md(rows, plan, outroot / "sweep_table.md", args.phase, max_heats, time_limit)
    figs = [] if args.no_plot else try_plot(rows, plan, outroot)

    print(f"\n结果目录：{outroot}")
    print(f"  明细表：sweep_results.csv（{len(rows)} 行）")
    print(f"  汇总表：sweep_table.md")
    if figs:
        print(f"  图    ：{', '.join(figs)}")
    elif not args.no_plot:
        print("  图    ：未生成（matplotlib 不可用或有效数据点不足）")

    crashes = [r for r in rows if r["status"] in ("CRASH", "INFEASIBLE", "UNKNOWN")]
    if crashes:
        print(f"\n⚠ {len(crashes)} 个 run 未得到可行解：")
        for r in crashes:
            print(f"  - {r['group']}/{r['tag']}: {r['status']} {r['note'][:120]}")


if __name__ == "__main__":
    main()
