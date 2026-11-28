# Code 交接 · B 题同轨排程

## 可信结论

队友 75 炉版本的 392 条吊运、317 条加工记录通过工序顺序和同车区间互斥检查，但无法直接在五车共轨模型中执行。以归档 CSV 的分钟边界为准，7 对异车吊运在同一分钟同一命名工位要求两台车同时占位。最易核对的是 06:26 的翻渣点，3# 的 `4623237_05_CC2SLAG` 落包和 4# 的 `4623260_07_SLAG2REP` 起吊。对单点工位模型及任意正间距，这是与具体距离参数无关的反例。04:20 的连铸机例子还应说明双臂位置没有展开。其余报告使用示意距离，不能据此数现场碰撞。

| 样本与模型 | 吊运 / 加工 | 不兼容任务对 | 释放至起吊累计，分钟 | 归档口径目标 W | 末任务完成，分钟 | 浇次内零间隙交接 |
|---|---:|---:|---:|---:|---:|---:|
| 5 炉，对照 | 26 / 21 | 7 | 11 | 181 | 287 | 2/2 |
| 5 炉，硬轨道 | 26 / 21 | 0 | 90 | 246 | 291 | 2/2 |
| 12 炉，对照 | 63 / 51 | 37 | 263 | 699 | 465 | 8/8 |
| 12 炉，硬轨道 | 63 / 51 | 0 | 456 | 851 | 469 | 8/8 |
| 20 炉，对照 | 103 / 83 | 74 | 744 | 1,402 | 569 | 16/16 |
| 20 炉，硬轨道 | 103 / 83 | 0 | 1,019 | 1,586 | 570 | 16/16 |
| 30 炉，硬轨道可行解 | 156 / 126 | 0 | 3,399 | 4,223 | 766 | 24/24 |

每组固定同一批制造命令（归档表按原有顺序取前 N 个），两侧保留队友方案的任务、设备分配、工时、软窗口目标和相同的零间隙浇次条件。5 炉实验额外把截止设为硬窗，两侧一致。5、12、20 炉的目标最优已由 CP-SAT 证明。30 炉是 175 秒内找到的可行解，6,618,207 的综合目标下界为 3,173,941。所有硬轨道结果未超归档截止。累计量按归档展平的释放时间相减，与历史配对基线的实际等候统计不同。多线程求解可能在 W 与完工时刻相同的并列解之间变化，文稿引用当前 CSV 的确定数值。

75 炉归档起吊时刻与任务分派的固定排程审计报告 257 个占用同期的间距反例、27 个跨车不相容接续、79 个同车空驶接续反例，共 363 对，按物理车序 2#、4#、3#、5#、1#、旧程序示意工位图、5 m、60 m/min。200 秒约束递增试验未得到完整证书，最终状态 `UNKNOWN`，最后一个返回的松弛候选仍有 175 对冲突，不能判断完整问题不可行。扩大真实数据验证可先用 30 炉见证作暖启动，再按浇次构造滚动窗口，并传递末时刻车位、设备占用和下一炉供包承诺。

## 事故与重排

从 5 炉硬截止排程出发，在 02:07 冻结已启动的六条吊运和六条加工、当时五台车的坐标及已执行前缀。对照为全体尚未启动作业统一顺延事件时长。恢复采用先最小化纳入浇段的中断分钟数，再优化归档 W 和完工时刻。以下有限个现象是示意轨道和已知事件持续时间下的可复核反应，不是生产尺度或故障预测。

| 事件 | 连续浇铸间隙，分钟，顺延→恢复 | 释放至起吊，分钟 | 完工，分钟 | 说明 |
|---|---:|---:|---:|---|
| 26BD6619 可吊延迟 5 min | 5 → 3 | 185 → 126 | 296 → 294 | 第二炉开浇推迟 3 min |
| 26BD6619 可吊延迟 8 min | 8 → 3 | 242 → 129 | 299 → 294 | 前两炉保持开浇，第三炉晚 3 min |
| 3# 在 60 m 停 8 min | 8 → 4 | 250 → 146 | 299 → 295 | 5 m，冻结位置，1 次间隙 |
| 3# 在 60 m 停 18 min | 18 → 14 | 450 → 291 | 309 → 305 | 总间隙减少，次数反而由 1 增至 2 |
| 5# 在 100 m 停 18 min | 18 → 15 | 450 → 337 | 309 → 306 | 5 m，冻结位置，1 次间隙 |

8 分钟放行冲击的最早理论到达为 135 + 6 + 37 + 6 = 184 分钟，连续计划的第三炉开浇原为 182，因此仅工艺链就要求至少 2 分钟偏差。固定前缀、五车共轨和设备约束联合求解得到 3 分钟下界与见证。3# 故障令它继续作为 60 m 的固定不可穿越实体，不能把故障行车从轨道删除。每个恢复排程均满足来料截止且最小相邻间距为 5 m。

## 实现与限度

`rail.py` 复用团队 `code_01_ladle_scheduling_solver_v3.py` 的生产模型，在相同分钟分辨率加禁用起吊偏移区间。对每一对已选择车号的吊运，重叠时在交叠线段端点核对安全间距，前后接续时核对速度允许的可达性。固定每条带载任务在原始工时内的直线纵向轮廓，固定所有轨道端点、初始位置和已知故障车位置。硬轨道证书采用速度上限，即纵向各段可用不同恒定速度，不是统一以 60 m/min 全速运动，也未引入加速、制动或档位。平移后取单调位置的前后速度锥，给空闲车补轨迹。对所有全局事件结点线性插值，任两个相邻车的间距和轨道范围全程成立。对已固定的速度、有序性和示意几何有效。

初始车位为从西向东 0、60、120、180、240 m，轨道边限 −20/275 m，5 m 安全间距，60 m/min 共同速度上限。归档的坐标与蒋的示意翻渣、热修位置不同，此处沿用归档坐标和其工时以公平比较。车号次序按蒋 V3 的修订。台车接包与热修跨区的真实设备映射、铸机双臂与缓冲容量、钢温条件、几何和加速度须另校核，本轮生产先后与设备占用按归档模型。现有队友目标的次目标为完工时刻。整分钟的时间边界是模型时刻，不能与原始日志精确时间混用。

补做纵向总运行距离的独立 LP 验算。保持选定作业时刻、分派、所有带载轮廓与间距约束不动，把绝对位移线性化并求最小总位移。20 炉和 30 炉的构造轨迹分别已达到条件最优 11,889 m 和 16,906 m，对应按 60 m/min 上限换算的 198.15 min 和 281.77 min。该距离下界限制在各自固定排程，实际运行时长还依赖档位、加/减速度及每段运动。结果 `motion_20/minimum_motion.json`、`motion_30/minimum_motion.json`。

## 复算

在 `D:\美赛` 运行。`$py` 使用 Codex 捆绑 Python 或有 CP-SAT、pandas 和 matplotlib 的 Python。脚本找到同项目 `.deps` 后自动加入模块路径。所有复算路径均写入新目录，保留论文引用的原始输出。

```powershell
$py = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
$code = 'B题推进/04_code'
& $py -X utf8 "$code/rail.py" audit --out "$code/replay/audit"
& $py -X utf8 "$code/rail.py" repair --heats 20 --relaxed --time-limit 70 --iteration-limit 70 --workers 2 --out "$code/replay/relaxed_20"
& $py -X utf8 "$code/rail.py" repair --heats 20 --exhaustive --time-limit 180 --iteration-limit 180 --workers 4 --out "$code/replay/repaired_20"
& $py -X utf8 "$code/rail.py" repair --heats 30 --exhaustive --time-limit 175 --iteration-limit 175 --workers 4 --out "$code/replay/repaired_30"
& $py -X utf8 "$code/rail.py" repair --heats 0 --time-limit 200 --iteration-limit 22 --workers 2 --out "$code/replay/repaired_75"
& $py -X utf8 "$code/rail.py" repair --reference-repair "$code/repaired_5_exact" --delay 8 --exhaustive --hard-deadlines --allow-cast-gaps --time-limit 45 --iteration-limit 45 --workers 2 --out "$code/replay/release_8"
& $py -X utf8 "$code/rail.py" repair --reference-repair "$code/repaired_5_exact" --outage-crane 3 --outage-duration 8 --decision-time 127 --exhaustive --hard-deadlines --allow-cast-gaps --time-limit 45 --iteration-limit 45 --workers 2 --out "$code/replay/outage_3_8"
& $py -X utf8 "$code/verify_witness.py"
& $py -X utf8 "$code/minimize_motion.py" --schedule "$code/repaired_20" --out "$code/replay/motion_20"
& $py -X utf8 "$code/figure_rail.py" --repair "$code/repaired_20"
& $py -X utf8 "$code/figure_recovery.py"
```

图件 `figures/rail_witness_20heats.{pdf,svg,png}`、`figures/rolling_recovery_shock8.{pdf,svg,png}`。证据均采用相应目录的 `repair_summary.json`、`schedule_crane.csv`、`schedule_facility.csv` 与 `trajectory_knots.csv`。`verify_witness.py` 直接检查已发布结点的速度、间距、边界、载运轮廓、冻结前缀和停机位置，输出 `verification.json`。事故试验的归档 `tail_shift_*.csv` 以数值 `start_min` 和 `end_min` 为准，早期版本的 `*_clock` 列仍是名义计划显示值。图和表从数值分钟产生，重跑脚本会同步派生的显示列。

后续规模试验 `repaired_35_hint` 用 30 炉见证作暖启动，首个 35 炉可行解通过轨道检验并保留 28/28 个零间隙交接，但 9 个软窗口任务合计超时 818 分钟。它只说明允许这些迟到时的轨道可行性，30 炉仍是目前通过全部已纳入时间窗的最大案例。
