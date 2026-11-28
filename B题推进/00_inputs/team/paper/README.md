# paper —— 论文

英文论文为主交付，中文结果章供组内讨论。

---

## 一、文件

| 文件 | 页数 | 说明 |
|---|---|---|
| `paper_00_full_paper_draft_v1.pdf` | 25 | **主交付**。按 `2027年校赛论文模板.docx` 版式：承诺书页 → Summary Sheet → Contents → 正文 8 章 → AI 使用附录 |
| `paper_00_full_paper_draft_v1.docx` | — | 可编辑版。公式为 **206 个 Word 原生公式（OMML）**，14 图、34 表已嵌入 |
| `paper_00_full_paper_draft_v1.md` | — | 全文合并稿（构建脚本的中间产物） |
| `paper_01_introduction_section_v1.md` | — | 第 1 章 引言、第 2 章 假设与符号 |
| `paper_02_model_section_v1.md` | — | 第 3 章 数据标定、第 4 章 模型 |
| `paper_03_results_section_v1.md` | — | 第 5 章 算法、第 6 章 结果与灵敏度、场景二/三 |
| `paper_04_evaluation_section_v1.md` | — | 第 7 章 模型评价、第 8 章 结论、参考文献 |
| `paper_05_summary_section_v1.md` | — | 摘要页（Summary Sheet） |
| `paper_06_ai_use_appendix_v1.md` | — | 附录 A · AI 使用报告 |
| `paper_02_cjl_v1.md` | — | 中文模型章（素材稿，未出 PDF） |
| `paper_03_cjl_v1.md` / `.pdf` | 13 | 中文结果章（三层检验结构，9 图） |

## 二、命名

`paper_序号_内容_版本`。`00` = 全文，`01`–`06` = 章节；`cjl` = 个人版。

## 三、怎么改、怎么重建

**不要直接改这里的 PDF/DOCX**。正文源在 `MCM_Solver/_paper_en/`（英文）与 `MCM_Solver/_paper/`（中文），改完重建：

```bat
cd /d D:\NewSoftware-EnglishOnly\MCM_Solver\_paper_en
..\Scripts\python.exe build_paper_pdf.py     :: 出 paper_00_full_paper_draft_v1.pdf（25 页）
..\Scripts\python.exe build_paper_docx.py    :: 出 .docx（pandoc 3.5，公式转 OMML）
```

构建脚本会自动：套模板（Letter、上下 1 in、左右 0.75 in、Times New Roman）、
生成目录并两遍渲染定位页码、给正文加页码、把 `DRAFT — v1` 红线标在首页。

## 四、注意

- 首页有红色 **DRAFT — v1** 标记，定稿时在 `build_paper_pdf.py` 里去掉。
- 承诺书页的**队员姓名、学号为空**，提交前必须填。
- docx 里公式编号会丢失（Word 公式不支持 `\tag`），编号只在 PDF 中；排版以 PDF 为准。
