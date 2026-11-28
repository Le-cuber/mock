# code —— 正式版脚本

六个脚本，职责互不重叠，互不重复实现对方的求解逻辑。
命名格式 `code_两位序号_英文实义词_v版本.py`。

运行环境：`D:\NewSoftware-EnglishOnly\MCM_Solver\Scripts\python.exe`（venv，ortools 9.15 + pandas + matplotlib）。

---

## 一、脚本清单

| 文件 | 环节 | 作用 |
|---|---|---|
| `code_01_ladle_scheduling_solver_v3.py` | 求解 | 五级流水 L1 任务生成 → L2 窗压缩 → L3 EDF 暖启 → L4 CP-SAT → L5 独立校验；字典序目标（先压等待 $W$，再压延误 $R$） |
| `code_02_sensitivity_sweep_v2.py` | 灵敏度 | 只批量调用 `code_01`，自身不含求解逻辑；七组参数、粗扫 30 炉 / 精扫 75 炉；组内归一化避免重复求解引入伪趋势 |
| `code_03_figure_generator_chinese_v2.py` | 出图（中） | 21 张中文图，供建模文档与中文结果章 |
| `code_04_figure_generator_english_v2.py` | 出图（英） | 24 张英文图，供英文论文；在中文版基础上加 `fig_22~24`（场景二/三） |
| `code_05_scenario2_kinematics_stochastic_v1.py` | 场景二 | 行车运动学行程（$a=0.10$、$b=0.15$ m/s²，档位 30/60/90/120，13 个 ±3 m 降速区限 30 m/min）＋随机时长蒙特卡洛 |
| `code_06_scenario3_disruption_repair_v1.py` | 场景三 | 故障重排：钉死已执行前缀，比较 S1 右移 / S2 三小时窗口 match-up / S3 全量重解 |

## 二、求解器的四个注入口

场景二、三**不复制求解逻辑**，而是给 `code_01` 装钩子：

| 钩子 | 作用 |
|---|---|
| `TRAVEL_FN` | 行程时间函数（场景二换运动学模型） |
| `HEAT_SEG_MULT` | 每炉每段的时长倍率（场景二抽样） |
| `CRANE_READY` / `FAC_READY` | 行车、工位最早可用时刻（场景三故障封锁） |
| `PINNED_CRANE` / `PINNED_FAC` | 把已执行的前缀钉在基准时刻，保住炉内先后链 |

钩子全空时，`v3` **逐位复现** `v2`：30 炉 $W^*=1{,}968$、75 炉 $W^*=331{,}685$，均已实测核对。

## 三、常用命令

```bat
:: 全日 75 炉，确定性时间 60（156 s 证得 OPTIMAL）
python code_01_ladle_scheduling_solver_v3.py --date 2026-10-11 --max-heats 75 --det-time 60

:: 参数覆盖
python code_01_ladle_scheduling_solver_v3.py --seg-scale 0.8 --drop-crane 3

:: 灵敏度扫描
python code_02_sensitivity_sweep_v2.py --phase coarse
python code_02_sensitivity_sweep_v2.py --phase fine --groups G3 G5

:: 场景二 / 三
python code_05_scenario2_kinematics_stochastic_v1.py --phase kinematics
python code_05_scenario2_kinematics_stochastic_v1.py --phase mc --samples 30
python code_06_scenario3_disruption_repair_v1.py --max-heats 30
```

⚠️ `--det-time` 不是可选项。墙钟限时下 75 炉只能拿到 `FEASIBLE`，且换一次运行换一个答案。

## 四、改名前后的对照（2026-11-28）

只改文件名与互相调用的路径，逻辑一行未动，故**版本号不升**。

| 旧名 | 新名 |
|---|---|
| `code_01_cjl_v0/v1/v2/v3.py` | `code_01_ladle_scheduling_solver_v0/v1/v2/v3.py` |
| `code_02_cjl_v1/v2.py` | `code_02_sensitivity_sweep_v1/v2.py` |
| `code_03_cjl_v1/v2.py` | `code_03_figure_generator_chinese_v1/v2.py` |
| `code_03_cjl_v3/v4.py` | `code_04_figure_generator_english_v1/v2.py` |
| `code_04_cjl_v1.py` | `code_05_scenario2_kinematics_stochastic_v1.py` |
| `code_05_cjl_v1.py` | `code_06_scenario3_disruption_repair_v1.py` |

旧版（`code_01` 的 v0–v2、`code_02` v1、`code_03` 中文 v1）留在 `MCM_Solver/` 原地，不进本目录。

## 五、辅助脚本（未纳入本目录）

排版与基线分析脚本仍在 `MCM_Solver/` 下，按需取用：

| 文件 | 作用 |
|---|---|
| `_baseline/md2pdf.py` | Markdown → PDF（无头 Edge 渲染，MathJax 本地） |
| `_paper_en/build_paper_pdf.py` | 合成英文论文 PDF（模板版式、目录、页码） |
| `_paper_en/build_paper_docx.py` | 用 pandoc 转 docx（公式为 Word 原生 OMML） |
| `_baseline/baseline.py` `compare.py` `check_cast.py` `util.py` | 现状基线口径与对照表 |
