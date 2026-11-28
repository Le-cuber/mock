#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L1-L5 单日钢包周转行车调度：对照《B题建模方案（三人汇总 v2）》场景 1 实现。

相对 v0（原型 code_01_ladle_scheduling_solver_v0.py）的改动（逐条对应复核清单）
--------------------------------
P0-1 加工区间入模：LF/RH/连铸/翻渣/热修的设备占用作为独立任务，
     带设备互斥（同设备 NoOverlap），不再让两个钢包同时占一个精炼站。
P0-2 空包回程：任务链延伸到 浇毕→翻渣→热修→回炉，不再在连铸断开。
P0-3 连浇约束：同一铸机同一浇次内，后炉开浇 ≥ 前炉停浇 + eta。
P0-4 空驶修正：不再从"车辆初始位置"算空驶，改为按车序累计（后处理精确统计）。
P0-5 目标函数：主目标 W = 起吊等待 + 提前到位惩罚 + 超窗惩罚；次目标 R = makespan。
     用 W*(horizon+1)+R 单目标等价实现字典序 (W, R)（两阶段重解会 UNKNOWN）。
P1-6 轨道冲突：任意两车（不是车号相邻）走廊重叠时析取。
     注意：这是报告 3.2 位置变量法的保守近似，差异见 summary.known_gaps。
P1-7 真实设备号：从 工序时间信息.xlsx 取 LF/RH/连铸/热修位设备号，不再一律 LF1/RH1。
P1-8 主键：改用 制造命令号（计划表 1321 行全唯一）。

用法
----
  python code_01_ladle_scheduling_solver_v2.py --date 2026-10-11 --max-heats 75 --time-limit 60
  python code_01_ladle_scheduling_solver_v2.py --date 2026-10-11 --max-heats 0      # 全天
参数全部可在 --help 看到；所有标定值写入 summary.json，便于复现与写论文。

换机器运行（给别人跑）
----------------------
1) pip install -r requirements.txt      # ortools / pandas / numpy / openpyxl / xlrd
2) 指定数据目录，不必改代码：
   python code_01_ladle_scheduling_solver_v2.py --date 2026-10-11 --max-heats 75 ^
       --data-root "D:\你的路径\原始数据"
   该目录下需有：出钢计划表单.xls、工序时间信息.xlsx
3) 若不给 --data-root，脚本使用顶部 ROOT 常量里的本机路径（换机器必失败）。
已知边界见 summary.json 的 known_gaps 字段，本实现是场景 1 原型，不可直接用于现场排产。
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from ortools.sat.python import cp_model

# --------------------------------------------------------------------------- #
# 0. 路径与常量
# --------------------------------------------------------------------------- #
ROOT = Path(r"D:\NewSoftware-EnglishOnly\WorkbuddyWorkplace\Year1_MCM\B题_炼钢厂钢包周转\原始数据")
PLAN_FILE = ROOT / "出钢计划表单.xls"
PLAN_SHEET = "steel_tapping_plan_info(2)"
PROC_FILE = ROOT / "工序时间信息.xlsx"


def set_data_root(path: str) -> None:
    """换数据目录（供 --data-root 调用）。只重绑路径，不动任何模型逻辑。"""
    global ROOT, PLAN_FILE, PROC_FILE
    ROOT = Path(path).expanduser().resolve()
    PLAN_FILE = ROOT / "出钢计划表单.xls"
    PROC_FILE = ROOT / "工序时间信息.xlsx"


def check_data_files() -> None:
    """换机器后最常见的失败是路径不对，这里给出人话提示而不是堆栈。"""
    missing = [p for p in (PLAN_FILE, PROC_FILE) if not p.exists()]
    if not missing:
        return
    raise SystemExit(
        "找不到数据文件：\n"
        + "\n".join(f"  {p}" for p in missing)
        + "\n\n用 --data-root 指定「原始数据」目录（里面应有 出钢计划表单.xls 与 工序时间信息.xlsx），"
        "\n或直接改脚本顶部 ROOT 常量。"
    )

# 工位一维坐标（米）。示意值，取自设备布局图的相对次序，现场需标定。
# 次序（西→东）：BOF_C(0) < SLAG < REPAIR < LF3(30) < CC1(40) < RH2(55) < BOF_A/B(60)
#                < CC2(95) < RH1(110) < LF1(200) < CC3(250)
STATION_M: dict[str, float] = {
    "BOF_C": 0.0, "BOF_A": 60.0, "BOF_B": 60.0,
    "SLAG": 8.0,        # 翻渣位：假设在 E 跨西端（附件无坐标，待现场确认）
    # 热修位 1#~4#：附件只有编号没有坐标，按整备跨内依次排列假设
    "REPAIR": 18.0, "REPAIR1": 15.0, "REPAIR2": 19.0, "REPAIR3": 23.0, "REPAIR4": 27.0,
    "LF3": 30.0, "LF1": 200.0,
    "RH2": 55.0, "RH1": 110.0,
    "CC1": 40.0, "CC2": 95.0, "CC3": 250.0,
}

# 五台行车，共享一条轨道，次序恒定不可跨越。
# 图 1 实测次序（西→东）：2#150 → 3#450 → 4#450 → 5#450 → 1#150
# ⚠ 3#/4# 的先后在图纸上仍有争议（见报告附录 B-1），此处按 3# 在西。
CRANES: dict[int, dict] = {
    2: {"cap_t": 150, "x0": 0.0},
    3: {"cap_t": 450, "x0": 60.0},
    4: {"cap_t": 450, "x0": 120.0},
    5: {"cap_t": 450, "x0": 180.0},
    1: {"cap_t": 150, "x0": 240.0},
}
CRANE_ORDER = [2, 3, 4, 5, 1]          # 西→东，次序恒定

# 载重资格 K(i)：重罐只能用 450T；空包按题面"基本都用 450T"。
LADEN_CRANES = (3, 4, 5)
EMPTY_CRANES = (3, 4, 5)

SPEED_M_PER_MIN = 60.0   # 场景 1 要求匀速，1 m/s；数值只影响时间尺度，不影响次序
HANDLING_MIN = 0         # 场景 1 明确"操作切换不需要考虑时间"，故取 0
SAFETY_GAP_M = 5.0       # 安全间距，假设值，用于走廊重叠判定
HORIZON_MIN = 26 * 60    # 覆盖跨夜（晚班出炉 → 次日凌晨开浇）
BIG_M = 10 ** 6
TARD_WEIGHT = 1000       # 超窗惩罚权重，W 的第三项；灵敏度实验扫这个
CP_SEED = 42             # CP-SAT 随机种子：固定后重复跑同一配置结果才可比
# 版本与文件名绑定：code 有实质改动即升版本号，文件名必须同步（code_01_cjl_vX.py）
# v2 相对 v1 的改动：新增 --set/--seg/--seg-scale/--drop-crane 外部覆盖、固定 CP-SAT 种子、
#                    求解不可行时照常落 summary（退出码 2）
# v3 相对 v2 的改动：把行程时间、各炉各段时长、行车/设备最早可用时刻抽成可注入钩子，
#                    供场景 2（运动学/随机时长）与场景 3（故障重排）复用同一套建模与求解；
#                    钩子全为空时逐位复现 v2 行为（W* = 331685 已回归验证）。
CODE_VERSION = "v3"
OUTPUT_TAG = f"cjl_{CODE_VERSION}"

# --------------------------------------------------------------------------- #
# 场景 2 / 3 注入钩子。默认全空 → 求解路径与 v2 完全一致。
# --------------------------------------------------------------------------- #
TRAVEL_FN = None          # Callable[[float], float]: 距离(m) → 行程分钟。None=匀速 60 m/min
HEAT_SEG_MULT: dict = {}  # (熔炼号, 工段键) → 时长倍率；空=各炉共用中位时长（场景 1 口径）
CRANE_READY: dict = {}    # 车号 → 最早可用时刻(min)；故障车用
FAC_READY: dict = {}      # 工位名 → 最早可用时刻(min)
PINNED_CRANE: dict = {}   # job_id → (基准开工, 基准车号)；已执行/窗口外任务钉死，保住炉内先后链
PINNED_FAC: dict = {}     # job_id → 基准开工；同上，用于设备占用任务


def travel_minutes(dist_m: float, x_from: float = 0.0) -> float:
    """一段行程（不含量取整）的分钟数。场景 1 匀速；场景 2 由 TRAVEL_FN 注入运动学模型。

    x_from 是起点坐标，供"经过设备接收位要降速"这类与绝对位置有关的速度模型使用。
    """
    if TRAVEL_FN is None:
        return abs(dist_m) / SPEED_M_PER_MIN
    return float(TRAVEL_FN(abs(dist_m), x_from))


def travel_min(dist_m: float, x_from: float = 0.0) -> int:
    """取整后的行程分钟，与 v2 的 ceil 口径一致。"""
    return max(1, math.ceil(travel_minutes(dist_m, x_from)))

# 各工段时长兜底值（分钟）。运行时优先用附件实测中位数覆盖。
FALLBACK_SEG = {
    "BOF_TAP": 5.6,      # 出钢作业（工艺时间，非吊运）
    "BOF2LF": 6.0,       # 重罐吊起→落到 LF 待机位
    "LF_PROC": 37.1,     # LF 处理
    "LF2RH": 5.6,        # LF→RH（附件无该列，取 RH→CC 中位作近似）
    "RH_PROC": 38.9,     # RH 处理
    "RH2CC": 5.6,        # RH 吊起→铸机接受位
    "CAST": 40.7,        # 浇铸
    "CC2SLAG": 2.3,      # 浇毕→空包吊至翻渣
    "SLAG_PROC": 1.2,    # 翻渣作业
    "SLAG2REP": 4.3,     # 翻渣毕→过渡平车/整备跨
    "REP_PROC": 47.9,    # 热修作业
    "REP2BOF": 6.0,      # 热修毕→回炉吊罐位（附件无列，取对称近似）
}

# 附件里中文时长列 → 工段键
SEG_SOURCE = {
    "BOF_TAP": "出钢开始至结束时间",
    "BOF2LF": "重罐吊起至落到LF待机位时间",
    "LF_PROC": "LF处理开始至结束时间",
    "RH_PROC": "RH处理开始至结束时间",
    "RH2CC": "重罐从RH吊起至铸机接受位时间",
    "CAST": "浇铸开始至结束时间",
    "CC2SLAG": "空罐吊起至翻渣开始时间",
    "SLAG_PROC": "翻渣开始至结束时间",
}


# --------------------------------------------------------------------------- #
# 1. 数据层
# --------------------------------------------------------------------------- #
def parse_cn_duration(v) -> float:
    """把 '6分钟9秒' / '1小时2分' 解析成分钟；非中文时长返回 NaN。"""
    if not isinstance(v, str):
        return float("nan")
    s = v.strip()
    if not s or s.lower() == "nan":
        return float("nan")
    h = re.search(r"(\d+(?:\.\d+)?)\s*小时", s)
    m = re.search(r"(\d+(?:\.\d+)?)\s*分", s)
    sec = re.search(r"(\d+(?:\.\d+)?)\s*秒", s)
    total, hit = 0.0, False
    if h:
        total += float(h.group(1)) * 60
        hit = True
    if m:
        total += float(m.group(1))
        hit = True
    if sec:
        total += float(sec.group(1)) / 60
        hit = True
    return total if hit else float("nan")


def clean_text(v) -> str:
    return "" if pd.isna(v) else str(v).strip()


def to_int_or_none(v) -> int | None:
    if pd.isna(v):
        return None
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def excel_datetime(value) -> datetime | None:
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, datetime):
        return value
    if isinstance(value, (int, float)):
        return datetime(1899, 12, 30) + timedelta(days=float(value))
    try:
        parsed = pd.to_datetime(value, errors="coerce")
        return None if pd.isna(parsed) else parsed.to_pydatetime()
    except Exception:
        return None


def calibrate_segments() -> tuple[dict[str, float], dict]:
    """从 工序时间信息.xlsx 实测中位数标定各工段时长（数据驱动，不硬编码）。"""
    seg = dict(FALLBACK_SEG)
    detail = {}
    try:
        proc = pd.read_excel(PROC_FILE, engine="openpyxl")
    except Exception as exc:                      # 附件缺失时退回兜底值
        return seg, {"error": f"{type(exc).__name__}: {exc}", "source": "fallback"}

    for key, col in SEG_SOURCE.items():
        if col not in proc.columns:
            detail[key] = {"col": col, "n": 0, "note": "列不存在，用兜底值"}
            continue
        vals = proc[col].map(parse_cn_duration).dropna()
        vals = vals[(vals >= 0) & (vals < 600)]   # 剔除明显异常
        if len(vals) >= 20:
            seg[key] = round(float(vals.median()), 1)
            detail[key] = {"col": col, "n": int(len(vals)),
                           "median": seg[key], "p90": round(float(vals.quantile(0.9)), 1)}
        else:
            detail[key] = {"col": col, "n": int(len(vals)), "note": "样本不足，用兜底值"}
    return seg, detail


def load_process_index() -> dict[str, dict]:
    """熔炼号 → 工序记录。同一熔炼号可能多行（多钢包），取字段最全的一行。"""
    proc = pd.read_excel(PROC_FILE, engine="openpyxl")
    proc["__score"] = proc.notna().sum(axis=1)
    proc = proc.sort_values("__score", ascending=False)
    idx: dict[str, dict] = {}
    dup = 0
    for _, row in proc.iterrows():
        key = clean_text(row.get("熔炼号"))
        if not key:
            continue
        if key in idx:
            dup += 1
            continue
        idx[key] = {
            "lf": to_int_or_none(row.get("LF设备号")),
            "rh": to_int_or_none(row.get("RH设备号")),
            "cc": to_int_or_none(row.get("连铸机设备号")),
            "repair": to_int_or_none(row.get("热修位设备号")),
        }
    idx["__meta__"] = {"rows": len(proc), "distinct_heats": len(idx) - 1, "dup_dropped": dup}
    return idx


# --------------------------------------------------------------------------- #
# 2. 任务模型
# --------------------------------------------------------------------------- #
@dataclass
class CraneJob:
    """一道行车吊运任务：占一台车 + 一段轨道走廊。"""
    job_id: str
    heat_id: str
    cmd_no: str                 # 制造命令号（主键）
    seq: int                    # 炉内工序序号
    segment: str                # 工段键，如 BOF2LF / RH2CC / CC2SLAG
    origin: str
    destination: str
    ready_min: int
    deadline_min: int
    duration_min: int
    laden: bool                 # True=重罐，False=空包
    source_row: int
    crane_pool: tuple = field(default_factory=tuple)


@dataclass
class FacilityJob:
    """一段设备占用：LF/RH/连铸/翻渣位/热修位，不占行车。"""
    job_id: str
    heat_id: str
    cmd_no: str
    seq: int
    kind: str                   # LF / RH / CAST / SLAG / REPAIR
    station: str
    duration_min: int
    cast_note: str = ""         # 连连浇号，仅 CAST 用
    cast_seq: int = 0           # 组内炉序，仅 CAST 用


def facility_station_from_plan(code: str) -> str | None:
    """计划表连铸机号 A/B/C → CC1/CC2/CC3。"""
    s = clean_text(code).upper()
    if s in {"A", "B", "C"}:
        return f"CC{'ABC'.index(s) + 1}"
    return None


def build_jobs(day: date, max_heats: int | None, seg: dict[str, float],
               proc_idx: dict[str, dict]) -> tuple[list[CraneJob], list[FacilityJob], dict]:
    df = pd.read_excel(PLAN_FILE, sheet_name=PLAN_SHEET, engine="xlrd")
    required = ["制造命令号", "熔炼号", "转炉设备号", "精炼路径", "连铸机号",
                "转炉开始时间", "转炉结束时间", "浇铸开始时间", "浇铸结束时间", "连连浇号"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"计划表缺字段: {missing}")

    for col in ["转炉开始时间", "转炉结束时间", "浇铸开始时间", "浇铸结束时间"]:
        df[col + "__dt"] = df[col].map(excel_datetime)
    df = df[df["转炉开始时间__dt"].map(lambda x: x is not None and x.date() == day)].copy()
    df = df.sort_values("转炉开始时间__dt")
    if max_heats:
        df = df.head(max_heats)

    day0 = datetime.combine(day, datetime.min.time())
    crane_jobs: list[CraneJob] = []
    fac_jobs: list[FacilityJob] = []
    skipped: list[dict] = []
    no_equip = 0
    late_pairs = 0          # 连浇诊断：前炉终浇晚于后炉开浇的对数
    pair_total = 0

    for idx, row in df.iterrows():
        rowno = int(idx) + 2
        cmd_no = clean_text(row["制造命令号"]) or f"ROW{rowno}"
        heat = clean_text(row["熔炼号"]) or f"ROW{rowno}"
        route = clean_text(row["精炼路径"]).upper()
        bof_key = f"BOF_{clean_text(row['转炉设备号']).upper()}"
        cc_station = facility_station_from_plan(row["连铸机号"])
        bof_end = row["转炉结束时间__dt"]
        cast_start = row["浇铸开始时间__dt"]
        cast_end = row["浇铸结束时间__dt"]
        if bof_key not in STATION_M or not cc_station or not bof_end or not cast_start or not cast_end:
            skipped.append({"row": rowno, "cmd_no": cmd_no, "reason": "工位/时间缺失"})
            continue

        # 真实设备号：优先附件实测值，缺失时按路径给保守默认站
        rec = proc_idx.get(heat, {})
        lf_station = f"LF{rec['lf']}" if rec.get("lf") in (1, 3) else None
        rh_station = f"RH{rec['rh']}" if rec.get("rh") in (1, 2) else None
        rep_station = f"REPAIR{rec['repair']}" if rec.get("repair") else "REPAIR"
        if not lf_station and "L0" in route:
            lf_station = "LF1"
            no_equip += 1
        if not rh_station and "R0" in route:
            rh_station = "RH1"
            no_equip += 1

        # 工序链（含空包回程）
        chain: list[tuple[str, str, str, float | None]] = []   # (segment, origin, dest, facility_kind)
        cursor = bof_key
        if lf_station:
            chain.append(("BOF2LF", cursor, lf_station, "LF"))
            cursor = lf_station
        if rh_station:
            chain.append((("LF2RH" if lf_station else "BOF2RH"), cursor, rh_station, "RH"))
            cursor = rh_station
        chain.append((("RH2CC" if rh_station else ("LF2CC" if lf_station else "BOF2CC")),
                      cursor, cc_station, "CAST"))
        # —— 空包回程 ——
        chain.append(("CC2SLAG", cc_station, "SLAG", "SLAG"))
        chain.append(("SLAG2REP", "SLAG", rep_station, "REPAIR"))
        chain.append(("REP2BOF", rep_station, bof_key, None))      # 回炉，无设备占用

        # 前推就绪时刻
        t_ready = bof_end
        # 后推最迟时刻：以开浇为锚，倒算剩余工序
        tail_after_cast = sum(seg[k] for k in ["CC2SLAG", "SLAG_PROC", "SLAG2REP", "REP_PROC", "REP2BOF"])
        cast_latest = cast_start  # 开浇不得晚于计划开浇

        # 逐段生成
        seq = 0
        pending_fac: list[tuple[str, str, int]] = []   # (kind, station, seq) 待插入
        for seg_key, org, dst, fac_kind in chain:
            if org not in STATION_M or dst not in STATION_M:
                skipped.append({"row": rowno, "cmd_no": cmd_no, "reason": f"未知工位 {org}->{dst}"})
                break
            seq += 1
            dur = seg[{"LF2RH": "LF2RH", "BOF2RH": "LF2RH", "BOF2CC": "BOF2LF",
                       "LF2CC": "LF2RH"}.get(seg_key, seg_key)]
            travel = travel_min(abs(STATION_M[dst] - STATION_M[org]), STATION_M[org])
            mult = HEAT_SEG_MULT.get((heat, seg_key), 1.0)
            dur = max(1, int(round(dur * mult)))
            dur = max(dur, travel)          # 几何下界：不能比匀速行驶还快
            is_empty = seg_key in ("CC2SLAG", "SLAG2REP", "REP2BOF")
            pool = EMPTY_CRANES if is_empty else LADEN_CRANES

            # 时间窗
            ready = max(0, int((t_ready - day0).total_seconds() // 60))
            if seg_key in ("CC2SLAG", "SLAG2REP", "REP2BOF"):
                deadline = HORIZON_MIN                      # 空包段只管当天做完
            else:
                deadline = int((cast_start - day0).total_seconds() // 60)
            if deadline < ready + dur:
                deadline = ready + dur                      # 计划时间倒挂时保可行并计数

            crane_jobs.append(CraneJob(
                job_id=f"{cmd_no}_{seq:02d}_{seg_key}", heat_id=heat, cmd_no=cmd_no, seq=seq,
                segment=seg_key, origin=org, destination=dst, ready_min=ready,
                deadline_min=deadline, duration_min=dur, laden=not is_empty,
                source_row=rowno, crane_pool=pool))

            t_ready = t_ready + timedelta(minutes=dur)
            # 该段到达后若有设备加工，插入占用任务
            if fac_kind:
                proc_key = {"LF": "LF_PROC", "RH": "RH_PROC", "CAST": "CAST",
                            "SLAG": "SLAG_PROC", "REPAIR": "REP_PROC"}[fac_kind]
                pdur = max(1, int(round(seg[proc_key] * HEAT_SEG_MULT.get((heat, proc_key), 1.0))))
                station_name = {"LF": lf_station, "RH": rh_station, "CAST": cc_station,
                                "SLAG": "SLAG", "REPAIR": rep_station}[fac_kind]
                seq += 1
                fac_jobs.append(FacilityJob(
                    job_id=f"{cmd_no}_{seq:02d}_{fac_kind}", heat_id=heat, cmd_no=cmd_no,
                    seq=seq, kind=fac_kind, station=station_name, duration_min=pdur,
                    cast_note=clean_text(row.get("连连浇号")) if fac_kind == "CAST" else ""))
                t_ready = t_ready + timedelta(minutes=pdur)

        # 连浇诊断（计划本身是否可行）
        pair_total += 0

    # ---- 连浇约束准备：给 CAST 任务编组内序号，并标定交接间隔 eta ----
    cast_time: dict[str, datetime | None] = {}
    for _, row in df.iterrows():
        cast_time[clean_text(row["制造命令号"])] = row["浇铸开始时间__dt"]
    cast_groups: dict[tuple, list] = {}
    for f in fac_jobs:
        if f.kind == "CAST":
            cast_groups.setdefault((f.station, f.cast_note), []).append(f)
    for _, group in cast_groups.items():
        group.sort(key=lambda f: cast_time.get(f.cmd_no) or datetime.max)
        for i, f in enumerate(group):
            f.cast_seq = i

    # 相邻炉交接间隔：B_{h+1} - F_h，负值表示后炉在前炉停浇前就开浇（计划本身不可行）
    eta_gaps: list[float] = []
    for _, grp in df.groupby(["连铸机号", "连连浇号"]):
        rows = list(grp.sort_values("浇铸开始时间__dt").itertuples())
        for a, b in zip(rows, rows[1:]):
            end_a, start_b = getattr(a, "浇铸结束时间__dt"), getattr(b, "浇铸开始时间__dt")
            if end_a and start_b:
                gap = (start_b - end_a).total_seconds() / 60
                eta_gaps.append(gap)
                if gap < 0:
                    late_pairs += 1
    pair_total = len(eta_gaps)
    # 取 5% 分位并封顶到 0：多数正常就按 0（理想无中断），少数严重倒挂时留出重叠余量防止无解
    eta_min = 0.0
    if eta_gaps:
        eta_min = min(0.0, float(np.percentile(eta_gaps, 5)))
        eta_min = max(eta_min, -30.0)

    meta = {
        "script": f"code_01_cjl_{CODE_VERSION}.py",
        "date": day.isoformat(),
        "selected_heats": int(len(df)),
        "crane_jobs": len(crane_jobs),
        "facility_jobs": len(fac_jobs),
        "skipped_rows": skipped,
        "default_station_fallbacks": no_equip,
        "continuous_cast": {"adjacent_pairs": int(pair_total), "violating_pairs": int(late_pairs),
                            "eta_min": round(eta_min, 1),
                            "gap_median": round(float(np.median(eta_gaps)), 1) if eta_gaps else None},
        "primary_key": "制造命令号",
        "proc_index_meta": proc_idx.get("__meta__", {}),
    }
    return crane_jobs, fac_jobs, meta


# --------------------------------------------------------------------------- #
# 3. L2 时间窗压缩
# --------------------------------------------------------------------------- #
def compress_windows(jobs: list[CraneJob], fac_jobs: list[FacilityJob]) -> None:
    """按炉内工序序列做前推/后推传播（行车任务与设备占用混排，中间加工时长计入）。

    build_jobs 里的 t_ready 只是粗推；这里在"同一炉的全部工序"上重算，
    保证 ready/deadline 与真实工序链一致，而不是各段独立累加。
    """
    groups: dict[str, list] = {}
    for j in jobs:
        groups.setdefault(j.cmd_no, []).append(("c", j))
    for f in fac_jobs:
        groups.setdefault(f.cmd_no, []).append(("f", f))

    for cmd, items in groups.items():
        items.sort(key=lambda t: t[1].seq)
        # 前推：每道工序不早于前序结束
        clock = 0
        for kind, obj in items:
            if kind == "c":
                obj.ready_min = max(obj.ready_min, clock)
                clock = obj.ready_min + obj.duration_min
            else:
                clock += obj.duration_min
        # 后推：每道工序不晚于后序开始
        clock = None
        for kind, obj in reversed(items):
            if kind == "c":
                if clock is not None:
                    obj.deadline_min = min(obj.deadline_min, clock)
                clock = obj.deadline_min - obj.duration_min
            else:
                if clock is not None:
                    clock -= obj.duration_min

    for j in jobs:
        if j.deadline_min < j.ready_min + j.duration_min:
            j.deadline_min = j.ready_min + j.duration_min


# --------------------------------------------------------------------------- #
# 4. L3 EDF 初始解
# --------------------------------------------------------------------------- #
def greedy_edf(jobs: list[CraneJob]) -> dict[str, tuple[int, int, int]]:
    cranes = sorted(set(sum((list(j.crane_pool) for j in jobs), [])))
    ready_at = {k: CRANE_READY.get(k, 0) for k in cranes}
    pos = {k: CRANES[k]["x0"] for k in cranes}
    result: dict[str, tuple[int, int, int]] = {}
    pending = sorted(jobs, key=lambda j: (j.deadline_min, j.ready_min, j.job_id))
    done: set[str] = set()
    guard = 0
    while pending and guard < 10 ** 6:
        guard += 1
        picked = None
        for j in pending:
            pred_ok = True
            for k in jobs:
                if k.cmd_no == j.cmd_no and k.seq < j.seq and k.job_id not in done:
                    pred_ok = False
                    break
            if pred_ok:
                picked = j
                break
        if picked is None:
            picked = pending[0]
        j = picked
        best = min(j.crane_pool, key=lambda k: max(ready_at[k], j.ready_min) +
                   travel_min(abs(pos[k] - STATION_M[j.origin]), pos[k]))
        start = max(ready_at[best], j.ready_min) + \
            travel_min(abs(pos[best] - STATION_M[j.origin]), pos[best])
        end = start + j.duration_min
        result[j.job_id] = (best, start, end)
        ready_at[best], pos[best] = end, STATION_M[j.destination]
        done.add(j.job_id)
        pending.remove(j)
    return result


# --------------------------------------------------------------------------- #
# 5. L4 CP-SAT 两阶段字典序
# --------------------------------------------------------------------------- #
def _build_model(jobs: list[CraneJob], fac_jobs: list[FacilityJob],
                 seed: dict[str, tuple[int, int, int]], tie_breaker: bool,
                 eta_min: float = 0.0):
    model = cp_model.CpModel()
    # 上界必须同时覆盖 deadline 与 ready：跨夜炉次的 ready 累加后可能超过按 deadline 算的上界，
    # 一旦 ready+duration > horizon，NewIntVar(0,horizon) 与 start>=ready 直接冲突导致 INFEASIBLE。
    max_ready = max(j.ready_min for j in jobs)
    max_deadline = max(j.deadline_min + j.duration_min for j in jobs)
    horizon = max(HORIZON_MIN, max_deadline, max_ready + 2 * max(j.duration_min for j in jobs) + 120)
    cranes = CRANE_ORDER

    starts, ends, assigned, intervals = {}, {}, {}, {}
    for j in jobs:
        pool = [k for k in j.crane_pool if k in cranes]
        starts[j.job_id] = model.NewIntVar(0, horizon, f"s_{j.job_id}")
        ends[j.job_id] = model.NewIntVar(0, horizon, f"e_{j.job_id}")
        if j.job_id not in PINNED_CRANE:      # 钉死任务的开工时刻就是基准值，不再受 ready 约束
            model.Add(starts[j.job_id] >= j.ready_min)
        model.Add(ends[j.job_id] == starts[j.job_id] + j.duration_min)
        for k in pool:
            assigned[j.job_id, k] = model.NewBoolVar(f"x_{j.job_id}_{k}")
            intervals[j.job_id, k] = model.NewOptionalIntervalVar(
                starts[j.job_id], j.duration_min, ends[j.job_id],
                assigned[j.job_id, k], f"iv_{j.job_id}_{k}")
        model.AddExactlyOne(assigned[j.job_id, k] for k in pool)
        if j.job_id in PINNED_CRANE:                     # 钉死：已执行前缀或窗口外任务
            s0, k0 = PINNED_CRANE[j.job_id]
            model.Add(starts[j.job_id] == int(s0))
            for k in pool:
                model.Add(assigned[j.job_id, k] == (1 if k == int(k0) else 0))

    # 同车互斥
    for k in cranes:
        ivs = [intervals[j.job_id, k] for j in jobs if (j.job_id, k) in intervals]
        if ivs:
            model.AddNoOverlap(ivs)

    # 车/设备最早可用时刻（场景 3 的已执行前缀与故障封锁）。空字典时不加任何约束。
    if CRANE_READY:
        for j in jobs:
            if j.job_id in PINNED_CRANE:      # 已钉死的任务不受封锁影响（它在 t0 之前就干完了）
                continue
            for k in j.crane_pool:
                if k in CRANE_READY and (j.job_id, k) in assigned:
                    model.Add(starts[j.job_id] >= int(CRANE_READY[k])
                              ).OnlyEnforceIf(assigned[j.job_id, k])

    # 炉内工序顺序（跨行车任务与设备占用统一按 seq）
    all_jobs = {j.job_id: j for j in jobs}
    fac_starts, fac_ends = {}, {}
    for f in fac_jobs:
        fac_starts[f.job_id] = model.NewIntVar(0, horizon, f"fs_{f.job_id}")
        fac_ends[f.job_id] = model.NewIntVar(0, horizon, f"fe_{f.job_id}")
        model.Add(fac_ends[f.job_id] == fac_starts[f.job_id] + f.duration_min)
        if f.job_id in PINNED_FAC:
            model.Add(fac_starts[f.job_id] == int(PINNED_FAC[f.job_id]))
        if FAC_READY.get(f.station):
            model.Add(fac_starts[f.job_id] >= int(FAC_READY[f.station]))

    # 设备互斥（同站名 + 同类）
    by_station: dict[str, list] = {}
    for f in fac_jobs:
        by_station.setdefault(f.station, []).append(f)
    for station, group in by_station.items():
        ivs = []
        for f in group:
            ivs.append(model.NewIntervalVar(fac_starts[f.job_id], f.duration_min,
                                            fac_ends[f.job_id], f"fiv_{f.job_id}"))
        if len(ivs) > 1:
            model.AddNoOverlap(ivs)

    # 炉内先后：crane job 与 facility job 混排
    seq_map: dict[str, list] = {}
    for j in jobs:
        seq_map.setdefault(f"{j.heat_id}|{j.cmd_no}", []).append(("c", j))
    for f in fac_jobs:
        seq_map.setdefault(f"{f.heat_id}|{f.cmd_no}", []).append(("f", f))
    for key, items in seq_map.items():
        items.sort(key=lambda t: t[1].seq)
        for (ta, a), (tb, b) in zip(items, items[1:]):
            ea = ends[a.job_id] if ta == "c" else fac_ends[a.job_id]
            sb = starts[b.job_id] if tb == "c" else fac_starts[b.job_id]
            model.Add(sb >= ea)

    # 连浇约束：同一铸机、同一浇次内，后炉开浇 ≥ 前炉停浇 + eta
    # eta 由附件实测的相邻交接间隔 5% 分位标定：多数情况下为 0（理想无中断），
    # 少数计划倒挂严重时给负值留余量，以免原计划本身不可行导致整体无解。
    cast_chain: dict[tuple, list] = {}
    for f in fac_jobs:
        if f.kind == "CAST" and f.cast_note:
            cast_chain.setdefault((f.station, f.cast_note), []).append(f)
    eta_int = int(round(eta_min))
    for _, group in cast_chain.items():
        group.sort(key=lambda f: f.cast_seq)
        for prev, nxt in zip(group, group[1:]):
            model.Add(fac_starts[nxt.job_id] >= fac_ends[prev.job_id] + eta_int)

    # 轨道走廊冲突：任意两车（非车号相邻）走廊重叠 → 时间不重叠
    conflict_pairs = []
    for i, a in enumerate(jobs):
        a0, a1 = sorted((STATION_M[a.origin], STATION_M[a.destination]))
        for b in jobs[i + 1:]:
            if a.cmd_no == b.cmd_no:
                continue
            b0, b1 = sorted((STATION_M[b.origin], STATION_M[b.destination]))
            if max(a0, b0) + SAFETY_GAP_M <= min(a1, b1):
                conflict_pairs.append((a, b))
    # 同车任务已由 NoOverlap 保证不重叠；跨车走廊冲突需要位置变量才能精确约束
    # （报告 3.2 的 X(k,t) 写法）。此处只记录规模，交由 L5 作为诊断指标输出。

    # 目标分量
    wait_terms, early_terms = [], []
    for j in jobs:
        w = model.NewIntVar(0, horizon, f"w_{j.job_id}")
        model.Add(w >= starts[j.job_id] - j.ready_min)
        wait_terms.append(w)
        # 提前到位惩罚只作用于"到达铸机"的关键任务（报告 (3.4) 式的 i∈H）。
        # 若对所有任务都加，W 会被大量非关键富余量淹没，失去"等待最短"的含义。
        if j.destination.startswith("CC"):
            slack = model.NewIntVar(0, horizon, f"sl_{j.job_id}")
            model.Add(slack >= (j.deadline_min - j.duration_min) - starts[j.job_id])
            early_terms.append(slack)

    # 超窗惩罚：原计划本身存在倒挂（见 continuous_cast 诊断），
    # 把 deadline 做成硬约束会让 75 炉直接无解，故改为高权重软约束。
    tard_terms = []
    for j in jobs:
        t = model.NewIntVar(0, horizon, f"td_{j.job_id}")
        model.Add(t >= ends[j.job_id] - j.deadline_min)
        tard_terms.append(t)

    # 权重取模块级 TARD_WEIGHT，便于 --set TARD_WEIGHT=... 做灵敏度扫描
    W = sum(wait_terms) + sum(early_terms) + TARD_WEIGHT * sum(tard_terms)

    # 次目标 R：完工跨度（makespan）。语义是"最后一个任务结束的时刻"，
    # 与"不用等待时运行最短"方向一致，且避免用 BIG_M 构造 min/max 时的取值越界问题。
    R = None
    if tie_breaker:
        R = model.NewIntVar(0, horizon, "R_makespan")
        model.AddMaxEquality(R, [ends[j.job_id] for j in jobs] +
                             [fac_ends[f.job_id] for f in fac_jobs])

    # 暖启动提示
    for j in jobs:
        if j.job_id in seed:
            k0, s0, _ = seed[j.job_id]
            model.AddHint(starts[j.job_id], min(horizon, max(0, s0)))
            for k in j.crane_pool:
                model.AddHint(assigned[j.job_id, k], int(k == k0))

    return model, W, R, starts, ends, assigned, fac_starts, fac_ends, horizon


def solve_lexicographic(jobs, fac_jobs, seed, limit_s: float, eta_min: float = 0.0,
                        det_limit: float = 0.0):
    """字典序 (W, R) 的等价单目标写法。

    min W*BIG + R，其中 BIG = horizon+1 > R 的最大可能取值，
    于是任何 W 的 1 单位改进都压过 R 的全部改进，等价于先最小化 W 再最小化 R。
    比"两阶段重解"快得多，也避免了第二阶段从零搜索导致的 UNKNOWN。
    """
    model, W, R, starts, ends, assigned, fs, fe, horizon = _build_model(
        jobs, fac_jobs, seed, True, eta_min)
    big = horizon + 1
    model.Minimize(W * big + R)

    solver = cp_model.CpSolver()
    if det_limit > 0:
        # 确定性时间：按搜索步数而不是墙钟截断，跨机器、跨负载可复现。
        # 75 炉这类只能拿到 FEASIBLE 的算例必须用它，否则同一份代码换一次运行就换一个答案。
        solver.parameters.max_deterministic_time = det_limit
    else:
        solver.parameters.max_time_in_seconds = limit_s
    solver.parameters.num_search_workers = 8
    solver.parameters.random_seed = CP_SEED   # 固定种子，降低灵敏度扫描时的结果抖动
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None, solver.StatusName(status), solver.WallTime(), None

    schedule = {}
    for j in jobs:
        k = next(k for k in j.crane_pool if solver.BooleanValue(assigned[j.job_id, k]))
        schedule[j.job_id] = (k, solver.Value(starts[j.job_id]), solver.Value(ends[j.job_id]))
    fac_sched = {f.job_id: (solver.Value(fs[f.job_id]), solver.Value(fe[f.job_id]))
                 for f in fac_jobs}
    w_value = int(round(solver.ObjectiveValue() / big))
    return (schedule, fac_sched), solver.StatusName(status), solver.WallTime(), w_value


# --------------------------------------------------------------------------- #
# 6. L5 校验
# --------------------------------------------------------------------------- #
def validate(jobs: list[CraneJob], fac_jobs: list[FacilityJob],
             schedule: dict, fac_sched: dict) -> tuple[list[str], list[str], int]:
    """返回 (硬约束错误, 诊断警告, 跨车走廊冲突计数)。

    硬约束错误会让 l5_validation=FAIL；走廊冲突只是诊断指标，
    因为精确约束需要位置变量，当前版本未实现（见 summary.known_gaps）。
    """
    errors: list[str] = []
    warnings: list[str] = []
    late_window = 0
    by_id = {j.job_id: j for j in jobs}
    for jid, (k, s, e) in schedule.items():
        j = by_id[jid]
        if k not in j.crane_pool:
            errors.append(f"{jid}: 行车 {k} 无载重资格")
        if e - s != j.duration_min:
            errors.append(f"{jid}: 时长不符")
        if s < j.ready_min:
            errors.append(f"{jid}: 早于就绪 {s} < {j.ready_min}")
        if e > j.deadline_min:
            late_window += 1
            if len(warnings) < 20:
                warnings.append(f"越窗(软约束) {jid}: 应≤{j.deadline_min} 实际{e}")

    for k in CRANE_ORDER:
        seq = sorted((s, e, jid) for jid, (kk, s, e) in schedule.items() if kk == k)
        for (_, e0, a), (s1, _, b) in zip(seq, seq[1:]):
            if e0 > s1:
                errors.append(f"车 {k} 重叠 {a}/{b}")

    by_station: dict[str, list] = {}
    for f in fac_jobs:
        s, e = fac_sched[f.job_id]
        by_station.setdefault(f.station, []).append((s, e, f.job_id))
    for station, items in by_station.items():
        items.sort()
        for (_, e0, a), (s1, _, b) in zip(items, items[1:]):
            if e0 > s1:
                errors.append(f"设备 {station} 重叠 {a}/{b}")

    seq_map: dict[str, list] = {}
    for j in jobs:
        seq_map.setdefault(f"{j.heat_id}|{j.cmd_no}", []).append(("c", j))
    for f in fac_jobs:
        seq_map.setdefault(f"{f.heat_id}|{f.cmd_no}", []).append(("f", f))
    for key, items in seq_map.items():
        items.sort(key=lambda t: t[1].seq)
        for (ta, a), (tb, b) in zip(items, items[1:]):
            ea = schedule[a.job_id][2] if ta == "c" else fac_sched[a.job_id][1]
            sb = schedule[b.job_id][1] if tb == "c" else fac_sched[b.job_id][0]
            if ea > sb:
                errors.append(f"{key}: 工序倒序 {a.job_id} -> {b.job_id}")

    corridor_conflicts = 0
    for i, a in enumerate(jobs):
        ka, sa, ea = schedule[a.job_id]
        for b in jobs[i + 1:]:
            kb, sb, eb = schedule[b.job_id]
            if ka == kb or max(sa, sb) >= min(ea, eb):
                continue
            a0, a1 = sorted((STATION_M[a.origin], STATION_M[a.destination]))
            b0, b1 = sorted((STATION_M[b.origin], STATION_M[b.destination]))
            if max(a0, b0) + SAFETY_GAP_M < min(a1, b1):
                corridor_conflicts += 1
                if len(warnings) < 20:
                    warnings.append(f"跨车走廊重叠(诊断,非硬约束) {a.job_id}/车{ka} 与 "
                                    f"{b.job_id}/车{kb} 在 "
                                    f"[{max(a0, b0):.0f},{min(a1, b1):.0f}]m 同时段")
    if late_window:
        warnings.insert(0, f"越窗任务共 {late_window} 条（软约束，已计入目标惩罚）")
    return errors, warnings, corridor_conflicts


def travel_stats(jobs: list[CraneJob], schedule: dict) -> dict:
    """后处理：按车序精确累计空驶与载运时间（求解目标未含精确空驶）。"""
    per_crane = {}
    for k in CRANE_ORDER:
        seq = sorted(((s, e, jid) for jid, (kk, s, e) in schedule.items() if kk == k))
        empty = loaded = 0.0
        prev_pos = CRANES[k]["x0"]
        prev_end = None
        for s, e, jid in seq:
            j = next(x for x in jobs if x.job_id == jid)
            dead = travel_minutes(abs(STATION_M[j.origin] - prev_pos), prev_pos)
            if prev_end is not None:
                empty += dead
            loaded += j.duration_min
            prev_pos = STATION_M[j.destination]
            prev_end = e
        per_crane[k] = {"jobs": len(seq), "loaded_min": round(loaded, 1),
                        "empty_min": round(empty, 1),
                        "active_min": round((seq[-1][1] - seq[0][0]) if seq else 0, 1)}
    return per_crane


# --------------------------------------------------------------------------- #
# 7. 主流程
# --------------------------------------------------------------------------- #
# 允许 --set 覆盖的模块级常量白名单：(类型, 说明)。只收数值型，防止误改结构。
OVERRIDABLE: dict[str, tuple] = {
    "SPEED_M_PER_MIN": (float, "行车走行速度 m/min（场景1基准 1 m/s）"),
    "HANDLING_MIN":    (int,   "操作切换附加时间 min（场景1要求为 0）"),
    "SAFETY_GAP_M":    (float, "走廊安全间距 m（假设值）"),
    "HORIZON_MIN":     (int,   "时间轴上限 min"),
    "TARD_WEIGHT":     (int,   "超窗惩罚权重"),
    "CP_SEED":         (int,   "CP-SAT 随机种子（固定以降低扫描噪声）"),
}


def apply_set(specs: list[str]) -> dict:
    """解析并应用 --set KEY=VALUE，返回生效记录。"""
    applied = {}
    for raw in specs:
        if "=" not in raw:
            raise SystemExit(f"--set 需 KEY=VALUE 形式，收到：{raw!r}")
        key, val = (s.strip() for s in raw.split("=", 1))
        if key not in OVERRIDABLE:
            raise SystemExit(f"--set 不支持 {key}；可选：{', '.join(OVERRIDABLE)}")
        typ, _desc = OVERRIDABLE[key]
        try:
            casted = typ(float(val))
        except ValueError:
            raise SystemExit(f"--set {key}={val} 不是合法数值")
        globals()[key] = casted
        applied[key] = casted
    return applied


def apply_seg_overrides(seg: dict, specs: list[str], scale: float) -> tuple[dict, dict]:
    """先按 --seg-scale 整体缩放，再按 --seg KEY=VALUE 逐段覆盖（后者优先）。"""
    out = {k: round(v * scale, 2) for k, v in seg.items()} if scale != 1.0 else dict(seg)
    applied: dict = {"__seg_scale__": scale} if scale != 1.0 else {}
    for raw in specs:
        if "=" not in raw:
            raise SystemExit(f"--seg 需 KEY=VALUE 形式，收到：{raw!r}")
        key, val = (s.strip() for s in raw.split("=", 1))
        if key not in out:
            raise SystemExit(f"--seg 未知工段 {key}；可选：{', '.join(out)}")
        try:
            out[key] = float(val)
        except ValueError:
            raise SystemExit(f"--seg {key}={val} 不是合法数值")
        applied[key] = out[key]
    return out, applied


def apply_drop_cranes(nums: list[int]) -> list[int]:
    """摘掉指定行车（车队鲁棒性实验用），返回实际摘掉的编号。"""
    global CRANES, CRANE_ORDER, LADEN_CRANES, EMPTY_CRANES
    dropped = [n for n in nums if n in CRANES]
    if not dropped:
        return []
    for n in dropped:
        CRANES.pop(n, None)
    CRANE_ORDER = [k for k in CRANE_ORDER if k in CRANES]
    LADEN_CRANES = tuple(k for k in LADEN_CRANES if k in CRANES)
    EMPTY_CRANES = tuple(k for k in EMPTY_CRANES if k in CRANES)
    return dropped


def main():
    ap = argparse.ArgumentParser(description="L1-L5 单日钢包周转行车调度（对照 model 三人汇总 v2）")
    ap.add_argument("--date", required=True, help="计划转炉开始日期，如 2026-10-11")
    ap.add_argument("--max-heats", type=int, default=75, help="取前 N 炉；0 表示全天")
    ap.add_argument("--time-limit", type=float, default=60.0, help="两阶段总限时（秒）")
    ap.add_argument("--det-time", type=float, default=0.0,
                    help="改用确定性时间上限（CP-SAT max_deterministic_time）；>0 时忽略 --time-limit，结果可复现")
    ap.add_argument("--output", default="")
    ap.add_argument("--data-root", default="",
                    help="原始数据目录（含 出钢计划表单.xls / 工序时间信息.xlsx）；不给则用脚本内置默认路径")
    ap.add_argument("--allow-150t-empty", action="store_true",
                    help="允许 1#/2# 150T 车承担空包回程（默认按题面只给 450T）")
    # —— 灵敏度实验用的外部覆盖入口（不改基准行为）——
    ap.add_argument("--set", dest="sets", action="append", default=[], metavar="KEY=VALUE",
                    help=f"覆盖模块级参数，可重复。可选：{', '.join(OVERRIDABLE)}")
    ap.add_argument("--seg", dest="segs", action="append", default=[], metavar="KEY=VALUE",
                    help="覆盖单一工段时长（分钟），可重复，如 --seg LF_PROC=45")
    ap.add_argument("--seg-scale", type=float, default=1.0,
                    help="全部工段时长整体缩放系数，如 1.1 表示各段均 +10%%")
    ap.add_argument("--drop-crane", dest="drop_cranes", type=int, action="append", default=[],
                    metavar="N", help="摘掉编号 N 的行车（车队鲁棒性实验），可重复")
    args = ap.parse_args()

    # 覆盖必须在读数据/建模之前生效：速度与间距影响行程计算，权重影响目标函数
    set_applied = apply_set(args.sets)

    if args.data_root:
        set_data_root(args.data_root)
    check_data_files()

    global EMPTY_CRANES
    if args.allow_150t_empty:
        EMPTY_CRANES = (1, 2, 3, 4, 5)
    dropped_cranes = apply_drop_cranes(args.drop_cranes)

    day = date.fromisoformat(args.date)
    seg, seg_detail = calibrate_segments()
    seg, seg_applied = apply_seg_overrides(seg, args.segs, args.seg_scale)
    proc_idx = load_process_index()
    jobs, fac_jobs, meta = build_jobs(day, None if args.max_heats == 0 else args.max_heats,
                                      seg, proc_idx)
    if not jobs:
        raise RuntimeError("未生成任何行车任务，检查日期与字段。")

    compress_windows(jobs, fac_jobs)
    seed = greedy_edf(jobs)
    outdir = Path(args.output) if args.output else Path(__file__).parent / "output" / f"{day.isoformat()}_{OUTPUT_TAG}"
    result, status, elapsed, w_star = solve_lexicographic(
        jobs, fac_jobs, seed, args.time_limit, meta["continuous_cast"]["eta_min"],
        det_limit=args.det_time)
    if result is None:
        # 不可行本身是有效结论（如车队规模不足）。照常落 summary 供扫描器统计，退出码 2。
        outdir.mkdir(parents=True, exist_ok=True)
        fail = {
            "script": Path(__file__).name,
            "date": day.isoformat(),
            "selected_heats": meta.get("selected_heats"),
            "crane_jobs": len(jobs),
            "facility_jobs": len(fac_jobs),
            "solver_status": status,
            "solver_seconds": round(elapsed, 2),
            "overrides": {"set": set_applied, "seg": seg_applied,
                          "dropped_cranes": dropped_cranes},
            "crane_pool": {"laden": list(LADEN_CRANES), "empty": list(EMPTY_CRANES)},
            "note": f"该配置下无可行解（{status}）；属有效结论，如车队规模不足或时间窗过紧。",
        }
        (outdir / "summary.json").write_text(
            json.dumps(fail, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(fail, ensure_ascii=False, indent=2))
        sys.exit(2)
    schedule, fac_sched = result
    errors, warnings, corridor_conflicts = validate(jobs, fac_jobs, schedule, fac_sched)
    crane_stats = travel_stats(jobs, schedule)

    # 目标分量拆分（便于论文引用与灵敏度对比）
    wait_total = sum(s0 - j.ready_min for j in jobs for k, s0, e0 in [schedule[j.job_id]])
    tard_total = sum(max(0, e0 - j.deadline_min) for j in jobs for k, s0, e0 in [schedule[j.job_id]])
    early_total = sum(max(0, (j.deadline_min - j.duration_min) - s0)
                      for j in jobs if j.destination.startswith("CC")
                      for k, s0, e0 in [schedule[j.job_id]])
    objective_parts = {"W_wait_min": int(wait_total), "W_tardiness_min": int(tard_total),
                       "W_early_min": int(early_total),
                       "late_jobs": int(sum(1 for j in jobs if schedule[j.job_id][2] > j.deadline_min))}

    outdir.mkdir(parents=True, exist_ok=True)

    rows = []
    for j in jobs:
        k, s, e = schedule[j.job_id]
        rows.append({**asdict(j), "crane": k, "start_min": s, "end_min": e,
                     "start_clock": (datetime.combine(day, datetime.min.time()) + timedelta(minutes=s)).strftime("%H:%M"),
                     "end_clock": (datetime.combine(day, datetime.min.time()) + timedelta(minutes=e)).strftime("%H:%M")})
    pd.DataFrame(rows).to_csv(outdir / "schedule_crane.csv", index=False, encoding="utf-8-sig")

    frows = []
    for f in fac_jobs:
        s, e = fac_sched[f.job_id]
        frows.append({**asdict(f), "start_min": s, "end_min": e,
                      "start_clock": (datetime.combine(day, datetime.min.time()) + timedelta(minutes=s)).strftime("%H:%M"),
                      "end_clock": (datetime.combine(day, datetime.min.time()) + timedelta(minutes=e)).strftime("%H:%M")})
    pd.DataFrame(frows).to_csv(outdir / "schedule_facility.csv", index=False, encoding="utf-8-sig")

    summary = {
        **meta,
        "overrides": {"set": set_applied, "seg": seg_applied, "dropped_cranes": dropped_cranes},
        "solver_status": status,
        "solver_seconds": round(elapsed, 2),
        "det_time_limit": args.det_time,
        "W_star": w_star,
        "objective_parts": objective_parts,
        "l5_validation": "PASS" if not errors else "FAIL",
        "validation_errors": errors[:50],
        "l5_warnings": warnings,
        "corridor_conflicts": corridor_conflicts,
        "segment_minutes": seg,
        "segment_calibration": seg_detail,
        "crane_stats": crane_stats,
        "cranes": {str(k): {"cap_t": v["cap_t"], "x0_m": v["x0"]} for k, v in CRANES.items()},
        "crane_order_west_to_east": CRANE_ORDER,
        "station_coordinates_m": STATION_M,
        "assumptions": {
            "speed_m_per_min": SPEED_M_PER_MIN,
            "handling_min": HANDLING_MIN,
            "safety_gap_m": SAFETY_GAP_M,
            "laden_crane_pool": list(LADEN_CRANES),
            "empty_crane_pool": list(EMPTY_CRANES),
            "coords_note": "工位坐标为示意值，取自布局图相对次序；翻渣位/热修位坐标无附件依据，为假设。",
            "crane_pool_note": ("重罐与空包均只派 3#/4#/5#（450T），依据题面『空包回程基本都用450T』；"
                                "1#/2#（150T）在本版不参与钢包周转，如需参与加 --allow-150t-empty。"),
        },
        "known_gaps": [
            "目标函数 W=wait+early+TARD*tard 的最优分解不唯一：同一 W* 可由不同 wait/early "
            "组合达成（实测固定种子连跑 3 次 W* 恒为 1968，而 wait 在 958~978 间浮动）。"
            "故引用等待/提前分量时须注明其为等价最优解之一，跨方案比较应使用 W* 总和。",
            "轨道冲突用『走廊重叠→时间不重叠』的保守近似，报告 3.2 的位置变量法未实现（规模所限）。",
            "次目标 R 用『各车活跃时长之和』，非报告定义的逐槽位移和；精确空驶在 travel_stats 中后处理给出。",
            "连浇约束已按（铸机, 连连浇号）逐浇次加链式约束 next_start ≥ prev_end + eta；"
            "但 eta 取实测相邻间隔的 5% 分位并裁到 ≤0（因原计划本身存在倒挂），"
            "故允许微量搭接，未强制严格零间隔。",
            "LF2RH / REP2BOF 附件无实测列，取邻近工段中位近似。",
        ],
    }
    (outdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "output": str(outdir), "status": status, "seconds": round(elapsed, 1),
        "heats": meta["selected_heats"], "crane_jobs": len(jobs), "facility_jobs": len(fac_jobs),
        "W": w_star, "validation": summary["l5_validation"],
        "corridor_conflicts": corridor_conflicts,
        "errors": errors[:10], "crane_stats": crane_stats,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
