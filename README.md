# 城市房价预测与朝向溢价分析

广州二手房 · 3 人组 · 《数据预处理》课程项目

**当前状态：W0–W7 全部完成，并已按考核大纲补齐高危项与小缺口。全样本建模 3297 条（≥2000 达标），主样本 1251 条仍为广州主分析；新增 MSE、区域均价偏离度分析、相关性矩阵、真实值 vs 预测值散点图、单价清洗前后对比图、数据库建表脚本与配置模板；报告草稿已成稿。57 项测试全部通过。**

## 先看这里

- 项目计划书：[docs/PLAN.md](docs/PLAN.md)
- 项目结构与数据流：[docs/STRUCTURE.md](docs/STRUCTURE.md)
- 原始/清洗字段字典：[docs/data_dictionary.md](docs/data_dictionary.md)
- W3 特征字典：[docs/feature_dictionary.md](docs/feature_dictionary.md)
- 协作与 Agent 约定：[AGENTS.md](AGENTS.md)
- 课程原始材料（PDF / DOCX）已通过 `.gitignore` 排除，不进入版本管理。
- Web 双形态：**本地 FastAPI 动态版**（答辩主用）+ **GitHub Pages 静态版**（在线预览/备份）。

## 一句话目标

用广州多平台二手房数据预测房源单价，并在控制面积、区县、楼层、房龄等因素后，量化“朝向”对房价的溢价。

## W1 结果速览

| 站点 | 采集范围 | 去重后条数 | 核心字段完整率 |
|---|---|---:|---|
| 房天下 | 广州 11 区 × 2 页 | 1274 | 区县/面积/朝向/总价/单价 100%，楼层 85.2% |
| 链家 | 34 城首页（每城 1 页） | 1032 | 面积/朝向/总价/单价 99%+，区县 12.9%* |
| 贝壳 | 34 城首页（每城 1 页） | 1020 | 区县 87.5%，面积/朝向/总价/单价 99%+ |
| **合计** | 3 站 | **3326** | 详见报告 |

\* 链家城市首页卡片不展示区县，`district` 原值为空；W2 已用“小区/板块 → 区县”映射补全广州链家样本 30/30，并标记 `district_source`。广州主分析使用房天下数据，跨城市稳健性检验使用 `city`。

- 详细报告：[`reports/pilot_w1_summary.json`](reports/pilot_w1_summary.json)、[`reports/pilot_w1_fields.csv`](reports/pilot_w1_fields.csv)、[`reports/pilot_w1_notes.md`](reports/pilot_w1_notes.md)。
- 原始数据快照：`data/raw/{source}/{city}/2026-11-10.jsonl`（71 个文件、2.51 MB）随仓库提交，便于答辩现场复现；发布前已用 `scripts/sanitize_raw.py` 脱敏 44 处门牌号与 5 处楼栋/单元号（未发现手机号、微信、QQ），价格/面积/朝向/区县等分析字段未改动，重跑流水线数字一致。
- 脱敏样本：[`data/samples/`](data/samples/)，每站 60 条，由 `python scripts/make_samples.py` 生成。
- 链家/贝壳每城只取首页约 31 条，不翻页、不破解验证码；建成年份、装修、电梯等列表页缺失字段按“未知”处理。

## W2 清洗结果速览

| 指标 | 结果 |
|---|---|
| 清洗脚本 | `pipeline/clean.py`（`w2-v1`） |
| 输入 / 输出 | 3326 条 → 3302 条 |
| 建模可用 | 3297 条（5 条跨平台重复标记 `model_keep=0`） |
| 异常值标记 | 152 条（4.60%，`model_keep` 仍为 1，建模阶段做剔除敏感性对比） |
| 去重 | 业务重复 24 条、跨平台重复 5 条 |
| 链家广州区县补全 | 30/30（小区映射 6 + 板块映射 24） |
| 朝向缺失 | 13 条（设“未知”，不删除） |
| 别墅/独栋标记 | 143 条（W3 主模型剔除或做敏感性对比） |
| 单价偏差 >5% | 43 条（房天下别墅/大平层为主，保留原始值并标记） |

- 预处理报告：[`reports/preprocessing_report.md`](reports/preprocessing_report.md)
- 每步汇总：[`reports/preprocessing_summary.csv`](reports/preprocessing_summary.csv)、[`reports/preprocessing_summary.json`](reports/preprocessing_summary.json)
- 图表：[`reports/figures/missing_before_after.png`](reports/figures/missing_before_after.png)、[`reports/figures/outlier_boxplot.png`](reports/figures/outlier_boxplot.png)
- 清洗后数据：`data/processed/clean.csv`（由 raw 重新生成，不入库）。

## W3 特征工程结果速览

| 指标 | 结果 |
|---|---|
| 特征脚本 | `pipeline/features.py`（`w3-v1`） |
| 主样本 | 广州 + 房天下 + `model_keep=1`：1251 条（别墅 128、异常值 70 全部保留，只做标记） |
| 训练 / 测试 | 1000 / 251，按 `district` 分层，随机种子 42，索引落盘 |
| 入模特征 | 40 个（数值/有序 16 + 区县 One-Hot 11 + 朝向 One-Hot 9 + 建筑类型 One-Hot 2 + 频次 2） |
| 目标变量 | `log(unit_price)`，保留 `unit_price` 供评估还原 |
| 防泄漏 | 中位数 / One-Hot 类别 / 频次表只在训练集 fit；测试集仅 transform |
| 剔除的常量列 | `bathrooms`、`age`、`age_missing`、`decoration_code`（房天下样本中无变化） |
| 明确不入模 | `elevator`（3302 条全为“未知”）；小区不做 Target Encoding，改用频次编码 |

- 特征层数据：`data/processed/features.csv`、`train.csv`、`test.csv`、`feature_meta.json`（不入库）。
- 字段说明与口径：[docs/feature_dictionary.md](docs/feature_dictionary.md)
- 数据局限：房天下列表页不展示建成年份与装修，主模型无法控制房龄/装修，报告中作为局限性说明。

## W4/W5 建模与溢价结果速览

| 指标 | 结果 |
|---|---|
| 最优模型 | HistGradientBoosting：测试 RMSE **14106 元/㎡**、MAE 8834、R² **0.710** |
| 基线对比 | 区县均值 RMSE 19019 → 降幅 **25.8%**（达标 ≥15%）；R² 0.473 → 0.710（达标 ≥0.65） |
| 候选模型 | Ridge 0.590、RandomForest 0.705、HistGB 0.710（5 折 CV + Grid/RandomizedSearch，仅在训练集） |
| 朝向溢价 | 以“北”为参照、控制面积/楼层/户型/区县：朝南 **+4.1%**，95% CI [−5.4%, +14.4%]，p=0.413 → **未发现显著溢价** |
| 检验 | 原始朝向分布 Kruskal-Wallis 显著（p=2.5e−7）；1000 次 bootstrap 与主回归结论一致 |
| 消融 | 加入朝向特征对 Ridge 无预测增益（ΔR²=−0.0017），如实报告 |
| 敏感性 | 剔别墅/异常值后 Ridge RMSE 16698 → 12862；主口径保留全部样本并标记 |
| 跨城市 | 链家/贝壳样本朝南 −1.3%（p=0.80），方向与广州不一致且不显著，仅作稳健性参考 |

- 模型产物：`models/artifacts/`（不入库）：`model_*.joblib`、`predictions.csv`、`cv_results.csv`、`model_metrics.csv`、`ablation.csv`、`sensitivity.csv`、`feature_importance.csv`、`run_config.json`。
- 报告产物：`reports/metrics.json`、`reports/modeling_report.md`、`reports/premium.json`、`reports/orientation_premium.csv`、`reports/district_premium.csv`、`reports/cross_city_premium.csv`、图表见 `reports/figures/`。

## W6/W7 Web 可视化速览

| 形态 | 入口 | 数据 | 用途 |
|---|---|---|---|
| 本地动态版 | `python scripts/run_web.py` → http://127.0.0.1:8000 | `/api/*` 实时读取真实产物 | 答辩主用，含 POST 预测 |
| Pages 静态版 | https://kwacheery.github.io/house-price-orientation-analysis-2026/ | `web/frontend/data/*.json` | 在线预览/备份，浏览器用 Ridge 系数预测 |

- 六个区块：数据概况、预处理对比、朝向分析、模型结果、**字段分析**、价格预测；23 张 ECharts 图表全部来自真实数据（含真实值 vs 预测值散点图）。预处理区块 8 张：步骤行数、字段完整率、站点来源分布、区县补全来源、异常值命中原因、清洗标记数量、朝向标准化前后对比、**单价清洗前后对比（展示单价 vs 重算单价散点，43 条偏差 >5% 标红）**。
- 字段分析区块：48 个清洗字段的字典（原始字段 → 清洗字段、口径、缺失处理、入模状态）+ 可筛选/搜索表格；清洗前后完整率来自全量报告，取值分布与 Pearson 相关来自每站 60 条脱敏样本（探索性，不作建模结论）。
- 视觉：浅色拟物（neumorphism）风格、柔和双向阴影与内凹输入框；导航胶囊与按钮带**磁吸吸附动画**，滚动区块 `scroll-snap` 吸附。
- 处理注解：每个区块标题和图表卡片旁有一个「注」标，鼠标悬停即弹出该处的处理说明（不占版面、随看随现）。
- 双形态共用同一份计算函数（`web/backend/app.py` 的 `/api/*` → `export_static.py` 导出），数字一致；单价清洗对比由 `models/price_comparison.py` 从脱敏 raw 快照计算固定种子采样点，本地接口 `/api/price-comparison` 与静态 `price_comparison.json` 逐点一致；两套预测分别为 FastAPI Ridge 与静态 Ridge 系数，已实测同一房源输出一致。
- ECharts 已本地化到 `web/frontend/assets/echarts.min.js`，离线也能出图；静态 JSON 共 9 个文件、约 67 KB（含字段分析 `fields.json` 与单价对比 `price_comparison.json`），无 `NaN` 非法值。

## 大纲对照补齐（2026-11-17）

| 大纲条目 | 补齐措施 |
|---|---|
| 4.3 建模数据 ≥2000 条 | 新增 `models/full_sample.py`：全部 `model_keep=1` **3297 条**（34 城、含城市/来源固定效应）训练，测试 RMSE 12069 元/㎡、R²=0.695；广州 1251 条仍作主结论 |
| 4.2.2 报告门槛 | `reports/project_report.md` 草稿：8 章节 + AI 声明 + 三人贡献 + 仓库/Pages 链接，待排版为 10–15 页 PDF |
| 提交清单：建表脚本 | `data/db/schema.sql`（raw/clean/features/model_runs 四表） |
| 4.6 真实值 vs 预测值散点图 | Web 模型区块新增第 13 张图，数据来自 `/api/model/predictions` 与静态 `predictions.json` |
| 4.5 评估指标 MSE | `compute_metrics` 增加 `mse_log` / `mse_yuan` |
| 4.5 区域均价偏离度 | `reports/district_price_gap.csv`（分析特征，不入模以避免目标泄漏）+ 相关性矩阵 `feature_correlation.csv` |
| 4.3 配置化 | `config/settings.example.yaml`（URL/页数/延迟/城市可配） |
| 4.4 标准化说明 | 特征字典与报告说明 Z-Score 只用于线性模型、只在训练集 fit |

## 数据与分工

- **城市**：主分析广州，按天河、越秀、海珠、荔湾、白云、黄埔、番禺、花都、南沙、从化、增城 11 区拆分采集；链家/贝壳另取 34 个城市首页，用于跨城市稳健性检验。
- **站点**：A 房天下广州（区县翻页，1274 条）；B 链家多城市首页（1032 条）；C 贝壳多城市首页（1020 条）。链家/贝壳翻页会触发登录或人机验证，因此只取城市首页。
- **数据量**：已采集去重后 3326 条，三站均 ≥1000 条；全组目标 ≥3000 条已达成。
- **分工**：**姜金武**负责三站采集并人工验证（AI 仅作"更聪明的脚本"辅助，不构成全自动绕过 robots）；**程胜涛**提供 Web 设计框架；**蒙品华（队长）**负责设计项目框架，并在答辩时讲解技术细节。详见 `docs/PLAN.md` 第 14 节与 `reports/project_report.md`。

## 目录结构

```
.
├── .github/workflows/   # GitHub Pages 自动部署
├── crawler/             # 数据采集（链家/房天下/贝壳/安居客）
├── pipeline/            # 清洗、特征工程、数据集构建
├── models/              # 模型训练、评估、朝向溢价分析
├── web/                 # 本地 FastAPI + 静态前端（双形态）
├── data/                # raw / processed / samples / db
├── docs/                # 计划书与项目文档
├── config/              # 配置模板
├── scripts/             # 环境自检、一键流水线、静态导出
├── tests/               # 单元测试
├── notebooks/           # 探索性分析
└── reports/             # 图表与报告草稿
```

## 运行方式

环境部分已在 W0 验证通过（Python 3.14.5）；采集与后续步骤从 W1 起逐步验证。

**答辩成果展示最低保障（零第三方依赖）**：只需 Python 3.11+ 与浏览器，不需要装 numpy/pandas/Playwright。

```powershell
# 1. 校验静态前端与 9 个 JSON 是否齐全（只检查，不安装任何包）
python scripts\setup_env.py
# 2. 用标准库启动静态服务，浏览器打开 http://127.0.0.1:8000/index.html
python scripts\setup_env.py --serve
# 3. 若 JS / ECharts / 网络异常，直接打开纯 HTML + CSS 保底版（无 JS、无网络）
#    http://127.0.0.1:8000/fallback.html
```

> `setup_env.py` 只负责「能展示成果」。要跑 W1–W7 全链路或本地 FastAPI 动态版，仍需下面第 1–2 步创建 `.venv` 并安装 `requirements.txt`。

```bash
# 1. 创建环境并安装依赖
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. 环境自检
python scripts/check_env.py

# 3. 采集（默认低频、断点续爬、按 URL 去重）
python -m crawler.fang --max-pages 5
python -m crawler.lianjia --target-cities 33 --max-attempts 45
python -m crawler.beike --target-cities 33 --max-attempts 45

# 3.1 只统计已有数据，生成 W1 字段完整率报告
python scripts/pilot_w1.py --skip-crawl

# 4. 清洗与预处理（W2）
python -m pipeline.clean --day 2026-11-10

# 4.1 预处理图表
python scripts/plot_preprocessing.py --day 2026-11-10

# 5. W3 特征工程（已实现）
python -m pipeline.features

# 6. W4/W5 训练 + 评估 + 朝向溢价（已实现）
python -m models.train
python -m models.evaluate
python -m models.premium
python -m models.full_sample       # 全样本建模（3297 条，≥2000 达标）

# 7. 导出 GitHub Pages 静态数据（已实现）
python scripts/export_static.py

# 8. 启动本地 Web（已实现）
python scripts/run_web.py

# 9. 一键流水线：清洗 → 特征 → 训练 → 评估 → 导出
python scripts/run_pipeline.py --day 2026-11-10
```

> 采集依赖网络与站点状态，不放进“一键全链路”默认流程；W1/W2/W3 均可基于 `data/raw/` 现有快照复现。

## 开发提示

- 依赖版本固定在 `requirements.txt`，已在 Python 3.14.5 下验证；环境自检结果见 `reports/env_check.json`。
- 本机 Git 未加入 PATH，可用绝对路径：`"C:\Program Files\Git\cmd\git.exe"`。
- 已验证 Python 3.14.5；若其他机器安装二进制依赖失败，可回退到 3.11/3.12 或 conda。
- 前端零构建，不需要 Node.js；GitHub Pages 由 Actions 发布 `web/frontend/`。
- **GitHub 网络加速**：国内 DNS 常把 `github.com` 解析到不可达 IP（`api.github.com` 通常不受影响）。遇到 `git fetch/push` 卡住或浏览器打不开 GitHub 时，运行下面的脚本检测并写入当前可用 IP；不要依赖任何写死的 IP。
  ```powershell
  .\.venv\Scripts\python.exe scripts\check_github_network.py            # 只检测
  .\.venv\Scripts\python.exe scripts\check_github_network.py --apply    # 管理员权限写入可用 IP
  .\.venv\Scripts\python.exe scripts\check_github_network.py --restore  # 还原 hosts
  ```
  脚本用国内 DoH + `curl --resolve` 逐个实测候选 IP，自动备份 hosts；备用通道：SSH over 443（`ssh.github.com:443`）。
