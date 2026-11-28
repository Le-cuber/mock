"""code_06_scenario3_disruption_repair_v1.py — 场景 3：工序故障下的滚动重排（依赖 code_01_ladle_scheduling_solver_v3 的注入钩子）

场景 3 的题面要求：某工序发生故障、具备吊罐的时刻不确定时，如何调整调度方案，并且在
仍然满足生产计划的前提下让行车总运行时间最短。本脚本把"调整"落实成三种可执行策略，
在同一批扰动上对比：

  S1 右移（right-shift）  不动分配与次序，只把被卡住的任务往后推
  S2 局部重排（match-up）  只在滚动窗口 [t0, t0+Δ] 内重解，窗口外保持基准排程
  S3 全量重解（re-opt）    冻结已执行前缀，其余全部重解

扰动分三类：行车故障（某车停用 τ 分钟）、出钢推迟（某炉 ready 整体后移 δ 分钟）、
精炼超时（某炉某设备加工时长拉长）。每类扰动在三个触发时刻上各做一轮。

口径：基准排程由场景 1 模型解出（30 炉，OPTIMAL），所有 KPI 都是相对基准的差值，
基准自身作为参照行。冻结前缀用 code_01 的 CRANE_READY / FAC_READY 钩子实现。

用法：
  python code_06_scenario3_disruption_repair_v1.py --max-heats 30 --skip-mc-baseline
  python code_06_scenario3_disruption_repair_v1.py --max-heats 30 --cases crane_fail tap_delay
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "_scenario3"
FAC_KEY = {"LF": "LF_PROC", "RH": "RH_PROC", "CAST": "CAST",
           "SLAG": "SLAG_PROC", "REPAIR": "REP_PROC"}


def load_solver():
    p = HERE / "code_01_ladle_scheduling_solver_v3.py"
    spec = importlib.util.spec_from_file_location("c1mod", p)
    m = importlib.util.module_from_spec(spec)
    sys.modules["c1mod"] = m
    spec.loader.exec_module(m)
    return m


# --------------------------------------------------------------------------- #
# 基础：建任务、解基准
# --------------------------------------------------------------------------- #
def build(m, day: date, heats: int):
    seg, _ = m.calibrate_segments()
    proc = m.load_process_index()
    jobs, fac, meta = m.build_jobs(day, heats, seg, proc)
    m.compress_windows(jobs, fac)
    return jobs, fac, meta


def solve(m, jobs, fac, eta_min: float, limit_s: float, crane_ready=None, fac_ready=None):
    m.TRAVEL_FN = None
    m.HEAT_SEG_MULT = {}
    m.CRANE_READY = crane_ready or {}
    m.FAC_READY = fac_ready or {}
    # PINNED_* 由 pin_prefix 设置，这里不动
    seed = m.greedy_edf(jobs) if jobs else {}
    return m.solve_lexicographic(jobs, fac, seed, limit_s, eta_min)


def score(jobs, fac_jobs, crane_sched: dict, fac_sched: dict) -> dict:
    """按给定排程算 KPI（不依赖求解器）。"""
    wait = tard = early = 0
    late_cmd = set()
    for j in jobs:
        _, s, e = crane_sched[j.job_id]
        wait += max(0, s - getattr(j, "ready_ref", j.ready_min))
        td = max(0, e - j.deadline_min)
        tard += td
        if td > 0:
            late_cmd.add(j.cmd_no)
        if j.destination.startswith("CC"):
            early += max(0, (j.deadline_min - j.duration_min) - s)
    makespan = max([e for _, _, e in crane_sched.values()] +
                   [e for _, e in fac_sched.values()]) if crane_sched else 0
    return {"wait": int(wait), "tard": int(tard), "early": int(early),
            "late_heats": len(late_cmd), "makespan": int(makespan)}


# --------------------------------------------------------------------------- #
# S1：固定分配与次序，只做右移（事件仿真，不重解）
# --------------------------------------------------------------------------- #
def strategy_right_shift(m, jobs, fac_jobs, base_crane: dict, base_fac: dict,
                         blocked: tuple | None) -> tuple[dict, dict]:
    """按基准顺序推演：车被卡住就等，前序没完就等。忽略设备排队（S1 的乐观下界）。"""
    k_blk, t_from, t_to = (blocked if blocked else (None, -1, -1))
    order = sorted(jobs, key=lambda j: (base_crane[j.job_id][1], j.job_id))
    crane_free: dict[int, int] = {}
    crane_pos: dict[int, float] = {k: m.CRANES[k]["x0"] for k in m.CRANE_ORDER}
    heat_end: dict[str, int] = {}
    out: dict[str, tuple[int, int, int]] = {}
    for j in order:
        k = base_crane[j.job_id][0]
        start = max(j.ready_min, base_crane[j.job_id][1],      # 右移：以基准开工为下界
                    crane_free.get(k, 0), heat_end.get(j.cmd_no, 0))
        if crane_pos.get(k) is not None:
            start = max(start, crane_free.get(k, 0) +
                        m.travel_min(abs(crane_pos[k] - m.STATION_M[j.origin]), crane_pos[k]))
        if k == k_blk and start < t_to and start + j.duration_min > t_from:
            start = t_to                     # 被封锁的车：整段任务让到封锁结束
        end = start + j.duration_min
        out[j.job_id] = (k, start, end)
        crane_free[k] = end
        crane_pos[k] = m.STATION_M[j.destination]
        heat_end[j.cmd_no] = end

    # 设备占用按炉内次序顺推（同站冲突不再排队，S1 因此偏乐观）
    fac_out: dict[str, tuple[int, int]] = {}
    for f in sorted(fac_jobs, key=lambda x: (x.cmd_no, x.seq)):
        start = heat_end.get(f.cmd_no, 0)
        fac_out[f.job_id] = (start, start + f.duration_min)
        heat_end[f.cmd_no] = start + f.duration_min
    return out, fac_out


# --------------------------------------------------------------------------- #
# S2/S3：冻结前缀 + 重解
# --------------------------------------------------------------------------- #
def pin_prefix(m, jobs, fac_jobs, base_crane, base_fac, t0: int, window_end: int | None):
    """把已开工（以及窗口外）的任务钉在基准时刻，只放开窗口内的任务。

    钉死而不是删除，是为了保住炉内先后链与设备互斥——删掉前缀会让后续工序
    失去"不得早于前序结束"的约束，排出来的解看似更省时，实际不可执行。
    """
    pc, pf = {}, {}
    for j in jobs:
        k, s, e = base_crane[j.job_id]
        if s < t0 or (window_end is not None and s >= window_end):
            pc[j.job_id] = (s, k)
    for f in fac_jobs:
        s, e = base_fac[f.job_id]
        if s < t0 or (window_end is not None and s >= window_end):
            pf[f.job_id] = s
    m.PINNED_CRANE = pc
    m.PINNED_FAC = pf
    return len(pc), len(pf)


def clear_pins(m):
    m.PINNED_CRANE = {}
    m.PINNED_FAC = {}


# --------------------------------------------------------------------------- #
# 扰动构造
# --------------------------------------------------------------------------- #
def pick_targets(m, jobs, fac_jobs, base_crane, base_fac=None):
    """挑扰动对象：高峰时段的车与炉。"""
    starts = sorted(s for _, s, _ in base_crane.values())
    t_peak = int(starts[len(starts) // 2]) if starts else 0
    crane_load: dict[int, int] = {}
    for _, (k, s, e) in base_crane.items():
        crane_load[k] = crane_load.get(k, 0) + (e - s)
    busiest = max(crane_load, key=crane_load.get)
    # 扰动对象必须是"尚未开工"的炉：落在已执行前缀上的扰动没有重排意义
    first_start = {}
    for j in jobs:
        first_start[j.cmd_no] = min(first_start.get(j.cmd_no, 10 ** 9), base_crane[j.job_id][1])
    later = sorted((v, k) for k, v in first_start.items() if v >= t_peak)
    heat_pick = later[0][1] if later else (jobs[0].cmd_no if jobs else None)
    lf_pick = None
    if base_fac:
        cand = [(st, f.cmd_no) for f in fac_jobs if f.kind == "LF"
                for st in [base_fac[f.job_id][0]] if st >= t_peak]
        lf_pick = sorted(cand)[0][1] if cand else None
    return {"t_peak": t_peak, "busiest_crane": busiest,
            "heat": heat_pick or (jobs[0].cmd_no if jobs else None), "lf_heat": lf_pick}


def apply_tap_delay(jobs, cmd_no: str, delta: int):
    """出钢推迟：该炉全部任务的就绪时刻后移 delta（开浇时刻不变，直接吃掉余量）。"""
    for j in jobs:
        if j.cmd_no == cmd_no:
            j.ready_min += delta


def apply_process_overrun(fac_jobs, cmd_no: str, delta: int):
    """精炼超时：该炉第一道精炼设备占用延长 delta。"""
    for f in fac_jobs:
        if f.cmd_no == cmd_no and f.kind in ("LF", "RH"):
            f.duration_min += delta
            return True
    return False


# --------------------------------------------------------------------------- #
# 主实验
# --------------------------------------------------------------------------- #
def run_case(m, jobs, fac_jobs, eta_min, base_crane, base_fac, base_kpi,
             kind: str, params: dict, t0: int, limit_s: float) -> list[dict]:
    """一个扰动 × 三种策略。jobs/fac_jobs 为本次扰动的副本。"""
    delta = params.get("delta", 0)
    blocked = params.get("blocked")
    rows = []
    suffix = [j for j in jobs if base_crane[j.job_id][1] >= t0]
    suffix_ids = {j.job_id for j in suffix}
    base_suffix = score([j for j in jobs if j.job_id in suffix_ids], fac_jobs,
                        base_crane, base_fac)

    # S1 右移
    s1c, s1f = strategy_right_shift(m, jobs, fac_jobs, base_crane, base_fac, blocked)
    k1 = score(suffix, fac_jobs, {k: v for k, v in s1c.items() if k in suffix_ids},
               {k: v for k, v in s1f.items() if k in {f.job_id for f in fac_jobs}})
    rows.append({"kind": kind, "params": json.dumps(params, ensure_ascii=False),
                 "t0": t0, "strategy": "S1 right-shift", "solved": True,
                 "seconds": 0.0, **k1, "base_wait": base_suffix["wait"],
                 "base_tard": base_suffix["tard"], "base_late": base_suffix["late_heats"]})

    # S2 窗口重排 / S3 全量重解
    for label, window in (("S2 match-up", params.get("window", 180)), ("S3 re-optimise", None)):
        w_end = None if window is None else t0 + int(window)
        n_pc, n_pf = pin_prefix(m, jobs, fac_jobs, base_crane, base_fac, t0, w_end)
        cr = {}
        if blocked and blocked[0] is not None:
            k_blk, _, t_to = blocked
            cr[k_blk] = t_to
        res, status, sec, _ = solve(m, jobs, fac_jobs, eta_min, limit_s, crane_ready=cr)
        clear_pins(m)
        if res is None:
            rows.append({"kind": kind, "params": json.dumps(params, ensure_ascii=False),
                         "t0": t0, "strategy": label, "solved": False,
                         "seconds": round(sec, 1), "wait": None, "tard": None,
                         "early": None, "late_heats": None, "makespan": None,
                         "note": status})
            continue
        cc, ff = res
        kk = score(suffix, fac_jobs,
                   {k: v for k, v in cc.items() if k in suffix_ids}, ff)
        rows.append({"kind": kind, "params": json.dumps(params, ensure_ascii=False),
                     "t0": t0, "strategy": label, "solved": True,
                     "seconds": round(sec, 1), "status": status, **kk,
                     "base_wait": base_suffix["wait"], "base_tard": base_suffix["tard"],
                     "base_late": base_suffix["late_heats"]})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="场景 3：故障下的三种重排策略对比")
    ap.add_argument("--date", default="2026-10-11")
    ap.add_argument("--max-heats", type=int, default=30)
    ap.add_argument("--time-limit", type=float, default=30.0)
    ap.add_argument("--window", type=int, default=180, help="S2 滚动窗口长度（分钟）")
    ap.add_argument("--fail-durations", type=int, nargs="*", default=[15, 30, 60, 120])
    ap.add_argument("--delays", type=int, nargs="*", default=[10, 20, 30])
    a = ap.parse_args()

    m = load_solver()
    day = date.fromisoformat(a.date)
    jobs, fac_jobs, meta = build(m, day, a.max_heats)
    eta = meta["continuous_cast"]["eta_min"]

    res, status, sec, w = solve(m, jobs, fac_jobs, eta, 60.0)
    if res is None:
        raise SystemExit(f"基准无解：{status}")
    for j in jobs:
        j.ready_ref = j.ready_min          # KPI 的等待基准：计划就绪时刻（不随扰动漂移）
    base_crane, base_fac = res
    base_kpi = score(jobs, fac_jobs, base_crane, base_fac)
    print("baseline", json.dumps(base_kpi, ensure_ascii=False), "W*", w, "sec", round(sec, 1))

    tg = pick_targets(m, jobs, fac_jobs, base_crane, base_fac)
    print("targets", json.dumps(tg, ensure_ascii=False))

    rows: list[dict] = []
    t0s = [tg["t_peak"] - 60, tg["t_peak"], tg["t_peak"] + 60]

    # 1) 行车故障
    for tau in a.fail_durations:
        for t0 in t0s:
            jj = copy_jobs(jobs)
            ff = copy_fac(fac_jobs)
            rows += run_case(m, jj, ff, eta, base_crane, base_fac, base_kpi,
                             "crane_fail", {"crane": tg["busiest_crane"], "tau": tau,
                                            "blocked": (tg["busiest_crane"], t0, t0 + tau),
                                            "window": a.window}, t0, a.time_limit)
    # 2) 出钢推迟
    for d in a.delays:
        for t0 in t0s:
            jj = copy_jobs(jobs)
            ff = copy_fac(fac_jobs)
            apply_tap_delay(jj, tg["heat"], d)
            rows += run_case(m, jj, ff, eta, base_crane, base_fac, base_kpi,
                             "tap_delay", {"heat": tg["heat"], "delta": d,
                                           "window": a.window}, t0, a.time_limit)
    # 3) 精炼超时
    for d in a.delays:
        if not tg["lf_heat"]:
            continue
        for t0 in [tg["t_peak"]]:
            jj = copy_jobs(jobs)
            ff = copy_fac(fac_jobs)
            if not apply_process_overrun(ff, tg["lf_heat"], d):
                continue
            rows += run_case(m, jj, ff, eta, base_crane, base_fac, base_kpi,
                             "process_overrun", {"heat": tg["lf_heat"], "delta": d,
                                                 "window": a.window}, t0, a.time_limit)

    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df["d_wait"] = df["wait"] - df["base_wait"]
    df["d_tard"] = df["tard"] - df["base_tard"]
    df["d_late"] = df["late_heats"] - df["base_late"]
    df.to_csv(OUT / "repair_matrix.csv", index=False, encoding="utf-8-sig")

    summ = {"baseline": {**base_kpi, "W_star": w, "status": status, "seconds": round(sec, 1)},
            "targets": tg, "heats": a.max_heats, "rows": int(len(df)),
            "by_strategy": (df.dropna(subset=["wait"]).groupby("strategy")[
                ["d_wait", "d_tard", "d_late", "seconds"]].mean().round(1).to_dict("index"))}
    (OUT / "repair_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=2)[:2500])


def copy_jobs(jobs):
    import copy
    return copy.deepcopy(jobs)


def copy_fac(fac_jobs):
    import copy
    return copy.deepcopy(fac_jobs)


if __name__ == "__main__":
    main()
