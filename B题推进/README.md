# B 题钢包周转与行车排产

本目录是 2027 年电子科技大学模拟赛 B 题的独立工作副本。原班次、队友建模与程序、评审、早期初稿和用户给的 2025 E 题范文均保留来源。原资料未覆盖。

| 阶段 | 产物 |
| --- | --- |
| Read | `01_read/handoff.md` 与 `format_reference.md`。题意、队友贡献、E 题范文的版式与写法。 |
| Analyse | `02_analyse/handoff.md`。共同炉次、三个场景的实验口径、档位重算、随机重放、图表。 |
| Model | `03_model/handoff.md`。五车保持顺序和间距的证明及修正排程所需约束。 |
| Code | `04_code/`。原解审计、同轨约束求解、轨迹证据、放松对照、因果重排。 |
| Write | `05_write/Problem_B_H095.pdf` 与同目录 `paper.md`。英文稿和可重建源。 |
| Reverse | `06_reverse/review.md`。独立检查与修改意见。 |

`00_inputs/manifest.csv` 包含每份源材料路径及 SHA-256。全文引用的队号 H095 来自队友汇总包。场景 1 的新结果均附示意几何和速度假设。论文安排独立于旧版 Word/PDF，便于保留队友早期记录及新版数字。

## 复算入口

在本目录的上一级运行。普通 Python 可复算 `reconcile.py`、`directional_kinematics.py`、`dispatch_replay.py` 和 `rail_margin.py`。求解、出图和排版使用 Codex 捆绑 Python 与 `B题推进/.deps` 的本地依赖。新机可以用 `00_inputs/teammate/requirements.txt` 安装队友依赖，另外安装 `matplotlib` 和 `reportlab`。

```powershell
python B题推进/02_analyse/reconcile.py
python B题推进/02_analyse/directional_kinematics.py
python B题推进/02_analyse/dispatch_replay.py
python B题推进/02_analyse/rail_margin.py
```

`02_analyse/reproduce_team.py baseline` 重跑队友 75 炉比较基线。带轨道约束的同批求解入口及故障实验见 `04_code` 交接。论文源和排版入口位于 `05_write`。
