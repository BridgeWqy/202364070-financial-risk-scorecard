# 上市公司财务风险预警与可解释记分卡

课程《人工智能工具应用实践》期末大作业（题目 E）配套源码与数据。

学号：202364070　姓名：吴桥雨　班级：2023级大数据管理与应用2班

**源码仓库（公开）：** https://github.com/BridgeWqy/202364070-financial-risk-scorecard

本项目用 80 家上市公司 3 年财务面板，按"用第 t 年年报信息预测第 t+1 年风险警示"的时点做特征筛选与泄漏排查，建立逻辑回归基准与随机森林对照，按时间滚动验证，并依据"漏判 : 误判 = 5 : 1"的代价比例推导分类阈值，最终输出 0—100 风险分、5 级预警与主要驱动因素。

## 一、数据

`01_数据/原始数据/` 为课程发放的脱敏面板数据，未做任何修改：

| 文件 | 说明 |
|---|---|
| `financial_panel.csv` | 财务面板主表（公司 × 年度 × 报表项目） |
| `company_info.csv` | 公司基本信息（行业、规模等） |
| `financial_panel_ext.csv`、`company_info_ext.csv` | 变更单（S3）追加的 20 家公司数据 |
| `03_字段清单.csv` | 字段名、含义、披露时点 |
| `01_数据/原始数据说明.md` | 口径与已知限制说明 |

清洗后数据在 `01_数据/清洗后数据/`：`features_clean.csv`（v1）、`features_clean_v2.csv`（变更后 v2）。

## 二、目录结构

```
01_数据/
  原始数据/            原始 CSV 与字段清单（只读）
  清洗后数据/          features_clean.csv、features_clean_v2.csv
  清洗脚本/            清洗与特征工程.py
02_分析/
  计算脚本或Notebook/  engine.py、engine_s3.py 等 12 个脚本
  中间结果/            results_part1.json、模型对比表.csv、阈值代价曲线.csv 等
  指标口径卡.csv、特征说明表.csv、模型评估记录.csv、风险等级映射.csv、个案数据.csv
03_应用/
  财务风险记分卡.html  单文件记分卡（数据内嵌，可直接双击打开）
  app_data.json        页面数据源
  启动说明.md
06_过程/              手算稿、对账表、泄漏排查表、决策日志、变更响应、AI纠错记录、答辩记录
AI使用记录.md          AI 工具使用与纠错留痕
```

## 三、环境

Python 3.10+（实测 3.13）。安装依赖：

```bash
pip install -r requirements.txt
```

核心依赖：pandas、numpy、scikit-learn、scipy；生成图表与 PDF 另需 Pillow、reportlab、pypdf。

## 四、复现步骤

所有脚本用相对路径定位项目根目录，可在任意位置用 Python 直接运行，无需改路径。按顺序执行：

```bash
# 1) 清洗与特征工程 → 01_数据/清洗后数据/features_clean.csv
python "01_数据/清洗脚本/清洗与特征工程.py"

# 2) 建模、滚动验证、阈值搜索、Top5 驱动 → 02_分析/中间结果/
python "02_分析/计算脚本或Notebook/engine.py"

# 3) 变更单响应（v1 vs v2 对比）→ results_s3.json、变更响应_v1v2差异表.csv
python "02_分析/计算脚本或Notebook/engine_s3.py"

# 4) 生成 4 张模板表（特征说明表、模型评估记录、风险等级映射、个案数据）
python "02_分析/计算脚本或Notebook/make_templates.py"

# 5) 记分卡页面数据 → 03_应用/app_data.json（数据自动内嵌进 HTML）
python "02_分析/计算脚本或Notebook/make_app_data.py"
```

随机种子固定为 `20261015`，两次运行结果一致；`engine.py` 输出的 `reconcile_all_pass` 用于校验手算与脚本结果逐条对齐。

如需重建图表与 PDF 报告，先建输出目录再运行：

```bash
mkdir -p "04_报告/图"
python "02_分析/计算脚本或Notebook/make_charts.py"   # 阈值代价曲线、ROC、Top5 驱动
python "02_分析/计算脚本或Notebook/make_pdf.py"      # Markdown → PDF
```

`make_frames.py`、`make_video.py`、`make_video_voice.py`、`make_voice.py` 用于演示视频，需要 ffmpeg 与本地讲解录音，非分析主链路，可跳过。

## 五、关键结果

时间滚动验证（2023 训练→2024 验证，2024 训练→2025 验证），测试集结果：

| 模型 | 阈值 | AUC | Recall | Precision | F1 |
|---|---|---|---|---|---|
| 逻辑回归（基准） | 0.5000 | 0.8305 | 0.4762 | 0.5000 | 0.4878 |
| 逻辑回归（代价最优阈值） | 0.1017 | 0.8305 | 0.9524 | 0.4545 | 0.6154 |
| 随机森林 | 0.1099 | 0.8031 | 0.9524 | 0.4000 | 0.5634 |

- 5:1 代价下最优阈值约 0.1017，相比 0.5 默认阈值，漏判从 11 家降到 1 家，Recall 由 0.4762 提升至 0.9524。
- 剔除泄漏字段 `audit_opinion`（审计意见为 ST 法定触发条件，属标签衍生）与 `pledge_ratio`（事件同步快照）后，模型不含未来信息。
- 变更单（合并 20 家公司、新行业、标签"连续两年只计首次"）后 v2 的 AUC 为 0.7800、原阈值下 Recall 0.9000；重标定阈值后 Recall 回升，结论方向不变。

## 六、说明

- 数据为课程发放的脱敏数据，仅用于课程作业分析，不构成任何投资建议。
- 记分卡为课程分析工具，输出仅作评审辅助，不能替代人工尽调。
- 手动计算结果与脚本对账见 `06_过程/手算稿/` 与 `06_过程/对账表/`。
