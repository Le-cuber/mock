"""code_05_scenario2_kinematics_stochastic_v1.py — 场景 2：随机时长 + 行车运动学（依赖 code_01_ladle_scheduling_solver_v3 的注入钩子）

场景 2 与场景 1 的差别只有两条假设：①各工序时长是"均值 + 波动"而非定值；②行车不是匀速，
启动/停止有加速度，走行分档位，经过设备接收位等特殊位置要降速避让。本脚本把这两条分别量化，
再用同一套 L1–L5 建模求解链重算，得出"这两条假设到底值多少分钟"。

三段实验：
  A. kinematics  运动学行程表：档位 × 加速度 × 让车限速 → 与匀速口径逐对比较
  B. sched       把运动学行程注入求解器，30 炉重解，看 ΔW*
  C. mc          按实测变异系数抽样各炉各段时长，N 次重解，给出 W 的分布与晚点概率

用法：
  python code_05_scenario2_kinematics_stochastic_v1.py --phase kinematics
  python code_05_scenario2_kinematics_stochastic_v1.py --phase sched
  python code_05_scenario2_kinematics_stochastic_v1.py --phase mc --samples 30
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = "v1"
OUT = HERE / "_scenario2"

# ---------------- 运动学参数（场景 2 题面：加速度、档位、特殊位置降速）----------------
GEARS = [30, 60, 90, 120]          # m/min，档位 1~4（1.0 m/s 为现场常用档，对应 60）
ACCEL = 0.10                       # m/s^2 起升/走行加速度（假设，题面未给数值）
DECEL = 0.15                       # m/s^2 制动减速度（假设）
ZONE_HALF_M = 3.0                  # 设备接收位两侧的降速区半宽（假设）
ZONE_CAP = 30.0                    # 降速区限速 m/min（假设）


def load_solver():
    """以模块方式载入 code_01_ladle_scheduling_solver_v3.py（v3 起提供 travel/duration/ready 注入钩子）。"""
    p = HERE / "code_01_ladle_scheduling_solver_v3.py"
    spec = importlib.util.spec_from_file_location("c1mod", p)
    m = importlib.util.module_from_spec(spec)
    sys.modules["c1mod"] = m           # dataclass 需要模块已注册，否则 __dict__ 缺失
    spec.loader.exec_module(m)
    return m


# --------------------------------------------------------------------------- #
# A. 运动学行程模型
# --------------------------------------------------------------------------- #
def zone_bounds(m) -> list[tuple[float, float]]:
    """设备接收位两侧的降速区。坐标取 code_01 的示意站表，含 LF/RH/铸机/翻渣/热修。"""
    xs = [m.STATION_M[k] for k in m.STATION_M
          if k.startswith(("LF", "RH", "CC", "SLAG", "REPAIR"))]
    return sorted((x - ZONE_HALF_M, x + ZONE_HALF_M) for x in xs)


def kinematic_minutes(dist_m: float, x_from: float, gear_m_min: float,
                      zones: list[tuple[float, float]], cap_m_min: float,
                      accel: float = ACCEL, decel: float = DECEL,
                      step_m: float = 1.0) -> float:
    """按速度曲线上限做前向/后向两遍传播，再积分求行程时间。

    路径按 1 m 离散，每点的速度上限 = min(档位速度, 该点若在降速区内则取降速上限)。
    前向用加速度推可达速度，后向用减速度推可停速度，两者取小即得实际速度曲线，
    最后逐格用梯形公式积分。比"每段当作静止到静止"更接近真实操作，也不会把
    降速区当成一次停车。
    """
    x0, x1 = (x_from, x_from + dist_m) if dist_m >= 0 else (x_from + dist_m, x_from)
    span = x1 - x0
    if span < 1e-9:
        return 0.0
    n = max(1, int(math.ceil(span / step_m)))
    dx = span / n
    vg, vc = gear_m_min / 60.0, cap_m_min / 60.0
    caps = []
    for i in range(n + 1):
        x = x0 + i * dx
        inside = any(lo <= x <= hi for lo, hi in zones)
        caps.append(min(vg, vc) if inside else vg)

    vf = [0.0] * (n + 1)
    for i in range(1, n + 1):
        vf[i] = min(caps[i], math.sqrt(vf[i - 1] ** 2 + 2.0 * accel * dx))
    vb = [0.0] * (n + 1)
    for i in range(n - 1, -1, -1):
        vb[i] = min(caps[i], math.sqrt(vb[i + 1] ** 2 + 2.0 * decel * dx))
    v = [min(vf[i], vb[i]) for i in range(n + 1)]

    t = 0.0
    for i in range(n):
        s = v[i] + v[i + 1]
        t += (2.0 * dx / s) if s > 1e-9 else dx / max(v[i], v[i + 1], 1e-3)
    return t / 60.0


def make_travel_fn(m, gear_m_min: float, zones=None, cap_m_min: float = ZONE_CAP):
    zones = zones if zones is not None else zone_bounds(m)
    return lambda dist_m, x_from=0.0: kinematic_minutes(
        dist_m, x_from, gear_m_min, zones, cap_m_min)


def constant_minutes(dist_m: float, speed_m_per_min: float = 60.0) -> float:
    return abs(dist_m) / speed_m_per_min


def phase_kinematics(m) -> dict:
    """逐对工位比较：匀速 vs 运动学（四档）耗时。"""
    stations = sorted(m.STATION_M.items(), key=lambda kv: kv[1])
    zones = zone_bounds(m)
    rows = []
    for o, xo in stations:
        for d, xd in stations:
            if o == d:
                continue
            dist = abs(xd - xo)
            base = constant_minutes(dist)
            row = {"origin": o, "destination": d, "dist_m": round(dist, 1),
                   "const_min": round(base, 3)}
            for g in GEARS:
                row[f"gear{g}_min"] = round(kinematic_minutes(dist, xo, g, zones, ZONE_CAP), 3)
            rows.append(row)

    # 用实际排程的 OD 组合加权，给出"一天多花多少分钟"
    import pandas as pd
    sched_p = HERE / "output" / "2026-10-11_cjl_v2" / "schedule_crane.csv"
    weighted = {}
    if sched_p.exists():
        df = pd.read_csv(sched_p, encoding="utf-8-sig")
        cnt = df.groupby(["origin", "destination"]).size().to_dict()
        lut = {(r["origin"], r["destination"]): r for r in rows}
        for g in GEARS:
            tot_c = tot_k = 0.0
            for (o, d), n in cnt.items():
                r = lut.get((o, d))
                if not r:
                    continue
                tot_c += n * r["const_min"]
                tot_k += n * r[f"gear{g}_min"]
            weighted[g] = {"const_min": round(tot_c, 1), "kinematic_min": round(tot_k, 1),
                           "delta_min": round(tot_k - tot_c, 1),
                           "delta_pct": round(100 * (tot_k / tot_c - 1), 1) if tot_c else None,
                           "moves": int(sum(cnt.values()))}

    import pandas as pd
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "travel_table.csv", index=False, encoding="utf-8-sig")
    res = {"phase": "kinematics", "pairs": len(rows), "zones": len(zones),
           "accel": ACCEL, "decel": DECEL, "zone_cap": ZONE_CAP,
           "weighted_by_actual_moves": weighted}
    (OUT / "kinematics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    return res


# --------------------------------------------------------------------------- #
# 统一：注入钩子 + 跑一次
# --------------------------------------------------------------------------- #
def install(m, travel_fn=None, mult=None, crane_ready=None, fac_ready=None):
    m.TRAVEL_FN = travel_fn
    m.HEAT_SEG_MULT = mult or {}
    m.CRANE_READY = crane_ready or {}
    m.FAC_READY = fac_ready or {}


def run_once(m, day: date, heats: int, limit_s: float, seg, proc_idx,
            travel_fn=None, mult=None):
    install(m, travel_fn=travel_fn, mult=mult)
    jobs, fac, meta = m.build_jobs(day, heats, seg, proc_idx)
    m.compress_windows(jobs, fac)
    seed = m.greedy_edf(jobs)
    res, status, sec, w = m.solve_lexicographic(jobs, fac, seed, limit_s,
                                                meta["continuous_cast"]["eta_min"])
    if res is None:
        return {"status": status, "W": None, "seconds": round(sec, 1), "heats": heats}
    sched, fsched = res
    wait = sum(s - j.ready_min for j in jobs for _, s, _ in [sched[j.job_id]])
    tard = sum(max(0, e - j.deadline_min) for j in jobs for _, _, e in [sched[j.job_id]])
    late_heats = len({j.cmd_no for j in jobs for _, _, e in [sched[j.job_id]]
                      if e > j.deadline_min})
    return {"status": status, "W": w, "wait": int(wait), "tard": int(tard),
            "late_heats": late_heats, "crane_jobs": len(jobs), "seconds": round(sec, 1),
            "heats": heats}


def phase_sched(m, day: date, heats: int, limit_s: float) -> dict:
    seg, _ = m.calibrate_segments()
    proc = m.load_process_index()
    base = run_once(m, day, heats, limit_s, seg, proc)
    rows = [{"config": "constant 60 m/min (Scenario 1)", "gear": 60, "kinematic": False, **base}]
    for g in GEARS:
        r = run_once(m, day, heats, limit_s, seg, proc, travel_fn=make_travel_fn(m, g))
        rows.append({"config": f"kinematic gear {g} m/min", "gear": g, "kinematic": True, **r})
    import pandas as pd
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "sched_kinematics.csv", index=False, encoding="utf-8-sig")
    return {"phase": "sched", "heats": heats, "rows": rows}


# --------------------------------------------------------------------------- #
# C. 随机时长：实测变异系数 → 抽样 → 重解
# --------------------------------------------------------------------------- #
CV_FALLBACK = {"LF2RH": "RH2CC", "REP2BOF": "SLAG2REP"}   # 附件无实测列，借邻近工段的波动


def segment_cv(m, robust: bool = True) -> dict:
    """用 工序时间信息.xlsx 的实测列估计各工段时长的变异系数。

    用中位数绝对偏差（MAD）而不是标准差：吊运类列（重罐吊起→落到 LF）里混着大量
    "车没空、等了 40 分钟"的记录，标准差会被这条尾巴撑到 1.5 以上，而那是排队等待、
    不是作业波动——模型本身正在优化这个等待，用它当作业波动等于重复计入。
    MAD 口径下 BOF2LF 的 CV 从 1.75 降到 0.23，与现场"多走几秒"的量级相符。
    """
    import pandas as pd
    proc = pd.read_excel(m.PROC_FILE, engine="openpyxl")
    cv, raw = {}, {}
    for key, col in m.SEG_SOURCE.items():
        if col not in proc.columns:
            continue
        v = proc[col].map(m.parse_cn_duration).dropna()
        v = v[(v >= 0) & (v < 600)]
        if len(v) < 20:
            continue
        med = float(v.median())
        if med <= 0:
            continue
        raw[key] = round(float(v.std(ddof=1) / v.mean()), 3)
        if robust:
            mad = float((v - med).abs().median())
            c = 1.4826 * mad / med
        else:
            c = float(v.std(ddof=1) / v.mean())
        cv[key] = round(min(max(c, 0.05), 0.60), 3)   # 物理上限：作业时长不会翻倍抖动
    for k, src in CV_FALLBACK.items():
        if src in cv:
            cv[k] = cv[src]
    return cv


FAC_KEY = {"LF": "LF_PROC", "RH": "RH_PROC", "CAST": "CAST",
           "SLAG": "SLAG_PROC", "REPAIR": "REP_PROC"}


def sample_multipliers(jobs, fac_jobs, cv: dict, rng: np.random.Generator,
                       clip=(0.55, 2.0)) -> dict:
    """按工段变异系数给每炉每段抽一个对数正态倍率（均值 1）。

    对数正态的 σ² = ln(1+cv²)，于是抽样分布的均值恰为 1，中位数略低于 1——
    与"计划给的是均值"这一题面假设一致。键与 build_jobs 内部用的一致：(熔炼号, 工段键)。
    """
    mult = {}

    def draw(key_str: str) -> float:
        c = cv.get(key_str, 0.15)
        sigma2 = math.log(1.0 + c * c)
        z = rng.lognormal(mean=-0.5 * sigma2, sigma=math.sqrt(sigma2))
        return float(min(max(z, clip[0]), clip[1]))

    for j in jobs:
        key = (j.heat_id, j.segment)
        if key not in mult:
            mult[key] = draw(j.segment)
    for f in fac_jobs:
        key = (f.heat_id, FAC_KEY.get(f.kind, ""))
        if key not in mult:
            mult[key] = draw(FAC_KEY.get(f.kind, ""))
    return mult


def phase_mc(m, day: date, heats: int, limit_s: float, n: int, seed: int) -> dict:
    import pandas as pd
    seg, _ = m.calibrate_segments()
    proc = m.load_process_index()
    cv = segment_cv(m)
    cv_raw = segment_cv(m, robust=False)

    jobs0, fac0, meta0 = m.build_jobs(day, heats, seg, proc)
    base = run_once(m, day, heats, limit_s, seg, proc)

    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        # 用同一份 jobs 结构抽倍率（键为 熔炼号+工段），再交由 run_once 重建
        mult = sample_multipliers(jobs0, fac0, cv, rng)
        r = run_once(m, day, heats, limit_s, seg, proc, mult=mult)
        rows.append({"sample": i, **r})
        print(f"  sample {i+1}/{n}: W={r.get('W')} tard={r.get('tard')} "
              f"late_heats={r.get('late_heats')} ({r.get('seconds')}s)", flush=True)

    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "mc_samples.csv", index=False, encoding="utf-8-sig")
    ok = df[df["W"].notna()]
    stats = {
        "phase": "mc", "heats": heats, "samples": int(len(ok)), "seed": seed,
        "segment_cv": cv, "segment_cv_raw": cv_raw,
        "baseline": base,
        "W": {"mean": round(float(ok["W"].mean()), 1), "p50": round(float(ok["W"].median()), 1),
              "p90": round(float(ok["W"].quantile(0.9)), 1),
              "max": int(ok["W"].max()), "min": int(ok["W"].min()),
              "uplift_pct": round(100 * (ok["W"].mean() / base["W"] - 1), 1)},
        "wait": {"mean": round(float(ok["wait"].mean()), 1),
                 "p90": round(float(ok["wait"].quantile(0.9)), 1)},
        "tard": {"mean": round(float(ok["tard"].mean()), 1),
                 "p90": round(float(ok["tard"].quantile(0.9)), 1),
                 "zero_share": round(float((ok["tard"] == 0).mean()), 3)},
        "late_heats": {"mean": round(float(ok["late_heats"].mean()), 1),
                       "p90": round(float(ok["late_heats"].quantile(0.9)), 1)},
    }
    (OUT / "mc_summary.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description="场景 2：随机时长与行车运动学")
    ap.add_argument("--phase", default="kinematics",
                    choices=["kinematics", "sched", "mc", "all"])
    ap.add_argument("--date", default="2026-10-11")
    ap.add_argument("--max-heats", type=int, default=30)
    ap.add_argument("--time-limit", type=float, default=60.0)
    ap.add_argument("--samples", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261128)
    a = ap.parse_args()

    m = load_solver()
    day = date.fromisoformat(a.date)
    out = {}
    if a.phase in ("kinematics", "all"):
        out["kinematics"] = phase_kinematics(m)
    if a.phase in ("sched", "all"):
        out["sched"] = phase_sched(m, day, a.max_heats, a.time_limit)
    if a.phase in ("mc", "all"):
        out["mc"] = phase_mc(m, day, a.max_heats, a.time_limit, a.samples, a.seed)
    print(json.dumps(out, ensure_ascii=False, indent=2)[:4000])


if __name__ == "__main__":
    main()
