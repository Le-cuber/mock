# 美赛 Agent 工作流

六个目录内的 `AGENTS.md` 分别定义 Read、Analyse、Model、Code、Write、Reverse。每一路 AI 都完整走一遍流程，队员可以同时看三个结果，再共同判断、改模型、改图和定稿。每个阶段写一份 `handoff.md` 交接证据和文件路径。初稿经 Reverse 审阅后会返给 Write 修订，再由 Reverse 复核。

| 角色 | 主要交接物 |
| --- | --- |
| Read | 题目要求、数据来源、缺口、论文格式观察 |
| Analyse | 子问题、决策量、对照组、验证和图表计划 |
| Model | 变量、方程、约束、基线、切换条件 |
| Code | 可运行代码、结果、图表数据、检查结果 |
| Write | 英文正文、综述、图表、致管理层信、AI 使用报告 |
| Reverse | 反例、数字核查、修订意见、需要人判断的事项 |

## 并行启动

在项目根目录运行下列命令。需要 Python 和已登录的 Codex CLI。在同一台电脑启动三条独立流水线，产物分别落在 `runs/team_a`、`runs/team_b`、`runs/team_c`。三个人也可在各自电脑使用同一命令并指定自己的运行名。CLI 使用本机配置，运行会消耗各自账户的额度。

```powershell
python run_workflow.py 01_read/problem.pdf --runs team_a team_b team_c --parallel 3
```

添加 `--list` 可以先查看阶段顺序和输出目录。若某阶段出错，打开该阶段的 `codex.log`。使用新运行名重跑。运行时每个角色的修改范围由提示明确约定，文件夹结构使三路输出可以独立比较。

## 已跑出的 2026 ICM D 题练习

这一轮采用公开题面，以 Atlanta Dream 为案例，按上述角色逐阶段完成。在接入真实客票、商业收入和合同数据前，财务部分的数字均为情景推演。论文采用可编辑源稿与生成脚本，另附代码结果和审阅记录。

```powershell
python 04_code/model.py
python 05_write/build_paper.py
```

第二步依赖 `reportlab`。`01_read/review_format.py` 依赖 `pypdfium2`。两个包均可在当前 Codex 捆绑 Python 中运行。公开样本与原始数据已经下载，`01_read/fetch_public.py` 可重新拉取。最终 PDF 见 `output/pdf/Atlanta_Dream_ICM_D.pdf`。

## B 题进展

[钢包周转与行车排产的最新进展](runs/b_h095_latest/README.md)
