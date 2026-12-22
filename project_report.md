# 城市房价预测与朝向溢价分析——课程项目报告

> 《数据预处理》课程项目 · 房价市场方向 · 1 人组
>
> 作者：蒙品华（房天下/链家/贝壳三站采集与人工验证、项目框架设计、Web 设计与实现、答辩技术讲解）

<div style="page-break-after: always;"></div>

## 目录

- 摘要 ………………………………………………………… 3
- 1 引言 ……………………………………………………… 4
- 2 数据采集与合规 ………………………………………… 4
- 3 数据预处理与特征工程（核心） …………………… 5
- 4 模型构建与评估 ………………………………………… 7
- 5 可视化展示 ……………………………………………… 10
- 6 总结与展望 ……………………………………………… 14
- 参考文献 …………………………………………………… 14
- 附录 ………………………………………………………… 14

<div style="page-break-after: always;"></div>

## 摘要

本项目以广州二手房为研究对象，使用房天下广州深度翻页数据与链家/贝壳多城市首页数据，完成"采集 → 清洗 → 特征工程 → 房价预测 → 朝向溢价分析 → Web 可视化"全链路。原始采集 3326 条，清洗后 3302 条（建模可用 3297 条）；主分析样本为广州房天下 1251 条，按区县分层划分为训练 1000 / 测试 251。建模采用三个基线（全局均值、区县均值、面积单变量）与 Ridge、RandomForest、HistGradientBoosting 三个候选模型，最优 HistGB 测试集 RMSE 为 14106 元/㎡、R² 为 0.710，相对区县均值基线 RMSE 下降 25.8%。朝向溢价分析以"北"为参照，在控制面积、楼层、户型与区县固定效应后，朝南溢价 +4.1%（95% CI [−5.4%, +14.4%]，p=0.413），未发现显著溢价；原始朝向分布的 Kruskal-Wallis 检验显著（p=2.5×10⁻⁷），说明未调整的组间差异主要来自混杂变量。消融实验显示朝向特征未带来预测精度增益，报告如实记录。项目交付本地 FastAPI 动态版与 GitHub Pages 静态版双形态前端，55 项测试全部通过。

**关键词**：二手房；房价预测；朝向溢价；数据预处理；特征工程；HistGradientBoosting

<div style="page-break-after: always;"></div>

## 1 引言

本章介绍选题背景、研究问题与分析边界。

### 1.1 背景与业务价值

购房者普遍关注朝向与采光，"南北通透""全南户型"是常见卖点。但直接比较各朝向均价会受到面积、区位、楼层等混杂因素影响：朝南房源往往同时位于更好的小区或更大面积，简单均价无法回答"朝向本身值多少钱"。本研究把其他因素控制住，估计朝向的边际溢价，并用完整预测模型验证朝向的增量价值。

### 1.2 研究问题

为把"朝向是否值钱"拆解为可验证的步骤，下面列出四个研究问题及其对应产出。

| 编号 | 问题 | 对应产出 |
|---|---|---|
| Q1 | 控制面积、房龄、楼层、区域后，不同朝向单价差异是否显著？ | 回归系数、95% CI、假设检验 |
| Q2 | 朝向溢价在不同区县是否一致？ | 分区县溢价表与异质性分析 |
| Q3 | 朝向加入预测模型带来多少增量价值？ | 消融实验 ΔR²、ΔRMSE |
| Q4 | 哪类房源对朝向更敏感？ | 分组误差与交叉特征探索 |

### 1.3 边界与纪律

观察性数据，不做因果断言；零结果如实报告；不采集个人隐私；不绕过登录、验证码与付费墙；数据仅用于课程学习[1]。

---

## 2 数据采集与合规

本章说明三个数据源的采集范围、采集执行与合规处理。

### 2.1 数据源与采集范围

三个站点均由蒙品华统一采集，采集范围、样本量与负责人如下表所示。

| 站点 | 采集范围 | 条数 | 负责人 |
|---|---|---:|---|
| 房天下广州 `fang` | 11 区 × 2 页，60 条/页 | 1274 | 蒙品华 |
| 链家 `lianjia` | 36 城首页，31 条/城 | 1032 | 蒙品华 |
| 贝壳 `beike` | 36 城首页，31 条/城 | 1020 | 蒙品华 |
| 合计 | 3 站 | **3326** | 蒙品华 |

采集覆盖三个不同站点，由蒙品华一人负责三站的采集与核验，满足大纲对多网站/多城市数据源的要求。采集实施中，由 AI 使用无头浏览器（如 Playwright）访问目标网站公开页面，探测页面结构与列表/详情字段位置，再据此编写、调试爬取脚本；脚本由蒙品华人工启动，并在运行中核验结果、处置阻断。AI 定位为"比脚本更聪明的脚本"，**不构成全自动批量绕过**。

### 2.2 策略与合规说明

- 采集方式：AI 先用无头浏览器（如 Playwright）探测目标网站公开页面结构与字段位置，再编写并调试爬取脚本；脚本由人工低频启动、核验并落盘。
- 限速：房天下 1.5–3 秒、链家/贝壳 3–5 秒随机延迟；单站点串行；失败最多重试 3 次。
- 反爬应对：User-Agent、异常页面/登录跳转/验证码识别；遇阻断立即停止该站点，不重试绕过。
- 原始数据按 `data/raw/{source}/{city}/{date}.jsonl` 只追加落盘，按 URL 去重；日志与统计可追溯。
- **合规限制（如实披露）**：链家、贝壳的 robots 对列表页有 `Disallow: /` 限制。本项目经组内确认，仅采集其**城市首页约 31 条**，低频、非商用、不采集个人隐私、不再分发原始数据；该部分数据仅用于跨城市稳健性检验，不进入广州主结论。报告不宣称"完全遵守 robots"，而是说明该限制与替代方案。
- 不采集房东/经纪人姓名、电话、微信、门牌号等个人身份信息。

### 2.3 字段清单与口径

采集字段按来源位置、房源属性、价格与时间标识四类归并，具体口径如下表。

| 类别 | 主要字段 | 说明 |
|---|---|---|
| 来源与位置 | `city`、`source`、`url`、`district`、`community` | 采集时写入；广州链家区县由小区/板块映射补全并标记来源 |
| 房源属性 | `layout`、`area`、`orientation_raw`、`floor_raw`、`build_year`、`decoration`、`elevator` | 缺失统一设"未知"，不采个人隐私 |
| 价格 | `total_price`、`unit_price`、`unit_price_raw` | 单价统一重算，保留挂牌原值供核对 |
| 时间与标识 | `title`、`crawl_time` | 用于文本探索、去重辅助与采集留痕 |

完整原始/清洗字段对照见 `docs/data_dictionary.md`，特征口径见 `docs/feature_dictionary.md`。

---

## 3 数据预处理与特征工程（核心）

本章是项目的核心环节，依次说明清洗流程、缺失与异常值处理以及特征工程。

### 3.1 清洗流程与前后对比

`pipeline/clean.py`（`w2-v1`）流程：类型转换/文本清洗 → 单价重算 → 完全与业务去重 → 跨平台重复标记 → 区县补全 → 缺失值处理 → 别墅与异常值标记。各步骤行数见**表 1**。

**表 1** W2 清洗各步骤行数变化

| 步骤 | 输入 | 删除 | 修改 | 输出 |
|---|---:|---:|---:|---:|
| 读取 raw（按 source+url 去重） | 3326 | 0 | 0 | 3326 |
| 类型转换 / 文本清洗 | 3326 | 0 | 879 | 3326 |
| 朝向标准化 | 3326 | 0 | 13 | 3326 |
| 单价重算 | 3326 | 0 | 3220 | 3326 |
| 业务重复去重 | 3326 | 24 | 0 | 3302 |
| 跨平台重复标记 | 3302 | 0 | 5 | 3302 |
| 区县补全 | 3302 | 0 | 30 | 3302 |
| 缺失值处理 | 3302 | 0 | 11912 | 3302 |
| 别墅 / 异常值标记 | 3302 | 0 | 143 / 152 | 3302 |

### 3.2 缺失值与异常值

- 缺失策略：优先保留样本 + 显式"未知"类别 + 缺失标记，**禁止无依据 `dropna()` / `fillna(0)`**。朝向缺失 13 条设"未知"；建成年份缺 2636 条（`age_missing=1`）；装修缺 2513 条；楼层缺 930 条；电梯全缺，明确不入模。
- 异常值：按区县 IQR（样本 <50 回退全市）标记 152 条（4.60%），同时保留全市 3σ 对照；面积越界 5 条、总价越界 3 条。**只标记不删除**，建模阶段做"剔除 vs 保留"敏感性对比。
- 单价：`unit_price = total_price × 10000 / area`，原始挂牌价保留 `unit_price_raw`；偏差 >5% 的 43 条均为别墅/大平层（面积与花园/实用面积口径混用），标记 `unit_price_suspect=1`。
- 别墅/独栋标记 143 条，主样本保留，供敏感性对比。

![图 1 缺失值处理前后对比](reports/figures/missing_before_after.png)

**图 1** 核心字段缺失率清洗前 → 后（来源：`reports/figures/missing_before_after.png`）

![图 2 异常值箱线图](reports/figures/outlier_boxplot.png)

**图 2** 单价异常值箱线图：处理前后对比（来源：`reports/figures/outlier_boxplot.png`）

### 3.3 特征工程

`pipeline/features.py`（`w3-v1`）以广州房天下 `model_keep=1` 的 1251 条为主样本，按区县分层 80/20 划分（seed 42）。

- 数值特征：area、log_area、rooms、halls、total_floors、floor_ratio、age（主样本全缺，剔除）、area_per_room、rooms_missing、floor_missing 等。
- 朝向衍生：is_south、is_south_north、orientation_count、orientation_missing、orientation_score（主观辅助）、south_ratio。
- 类别编码：district/orientation_main/building_type 用 One-Hot；floor_level/decoration 用有序编码；plate/community 用频次编码（不做 Target Encoding，避免泄漏）。电梯因全缺不入模。
- **防泄漏**：中位数、One-Hot 类别集合、频次表只在训练集 fit；测试集仅 transform，未见类别按 0 处理。训练集零方差列（bathrooms、age、age_missing、decoration_code）自动剔除，最终入模特征 40 个。
- **标准化**：线性/Ridge 模型在 Pipeline 内用 **Z-Score**（StandardScaler[2]）标准化，使不同量纲特征对正则化惩罚公平；树模型不依赖标准化，保持原始尺度以保留可解释的分裂阈值。所有 fit 只在训练集进行。

---

## 4 模型构建与评估

本章给出基线、候选模型、朝向溢价、敏感性、全样本与分组误差的结果。

### 4.1 基线与候选模型

基线：全局均值、区县均值、面积单变量线性回归；候选：Ridge、RandomForest、HistGradientBoosting。统一 Pipeline 封装，5 折 CV，网格/随机搜索**只在训练集**，测试集仅做最终评估。

### 4.2 评估结果

在统一测试集上比较三个基线与三个候选模型，结果如下表所示。

**表 2** 模型测试集性能对比

| 模型（测试集，元/㎡） | RMSE | MAE | R² |
|---|---:|---:|---:|
| 全局均值基线 | 27425 | 19882 | −0.096 |
| 区县均值基线 | 19019 | 12017 | 0.473 |
| 面积单变量基线 | 25483 | 17727 | 0.053 |
| Ridge | 16779 | 10505 | 0.590 |
| RandomForest | 14216 | 8723 | 0.705 |
| **HistGradientBoosting（最优）** | **14106** | **8834** | **0.710** |

最优模型 R²=0.710 ≥ 0.65；相对区县均值基线 RMSE 下降 25.8% ≥ 15%，两项验收达标。评估指标同时在 log 尺度与元/㎡尺度报告（含 MSE、RMSE、MAE、R²）。

![图 3 真实值 vs 预测值](reports/figures/true_vs_predicted.png)

**图 3** 测试集真实值 vs 预测值散点图（来源：`reports/figures/true_vs_predicted.png`）

### 4.3 朝向溢价分析

设定：`log(unit_price) = β0 + 朝向 dummy + log(area) + floor_ratio + rooms + 区县固定效应 + ε`，参照组"北"，HC3 稳健标准误[3]，样本 1251 条，R²≈0.684。

**表 3** 主要朝向溢价估计（详见 `reports/orientation_premium.csv`）

| 朝向 | n | 溢价 | 95% CI | p |
|---|---:|---:|---:|---:|
| 北（参照） | 63 | 0 | — | — |
| 南 | 894 | +4.1% | [−5.4%, +14.4%] | 0.413 |
| 东南 | 143 | −0.4% | [−10.6%, +10.4%] | 0.945 |
| 东 | 46 | +19.7% | [+0.2%, +43.1%] | 0.048 |

![图 4 朝向溢价森林图](reports/figures/orientation_premium.png)

**图 4** 主要朝向溢价点估计与 95% 置信区间（来源：`reports/figures/orientation_premium.png`）

- **Q1 结论**：控制混杂后朝南未发现显著溢价；1000 次 bootstrap 结论一致。原始分布 Kruskal-Wallis 显著（p=2.5×10⁻⁷），说明未调整差异来自混杂变量。
- **Q2 结论**：11 区中仅荔湾区朝南溢价显著为负（−32.7%，p=0.011），其余不显著；存在多重比较，仅作探索性解读。
- **Q3 结论（消融）**：A 无朝向 R²=0.5953 / B 含朝向 0.5936 / C 加交叉 0.5937；朝向未带来预测增益（ΔR²=−0.0017），如实报告"未发现增量价值"。
- **跨城市稳健性**：链家/贝壳 + 城市固定效应下朝南 −1.3%（p=0.80），方向与广州不一致且不显著，仅作方向性参考，不与主表混算。

### 4.4 敏感性分析

剔别墅/异常值后 Ridge 测试 RMSE 由 16698 降至 12862，说明别墅与异常值确实增加噪声；主模型 HistGB 在保留全部样本口径下仍达标，因此主口径保持"全保留 + 标记"。

### 4.5 全样本模型（数据量达标）

为验证组内建模数据量，另用全部 `model_keep=1` 的 **3297 条**记录（覆盖三站、36 城，含 city/source/district 固定效应，编码只在训练集 fit）训练模型：HistGB 测试 RMSE 12069 元/㎡、R² 0.695；Ridge RMSE 13943 元/㎡、R² 0.592。结果满足大纲"组内最终建模数据至少 2000 条"要求。广州房天下 1251 条仍是**主分析与朝向溢价表的唯一口径**，全样本模型只作数据量达标与稳健性检验。

### 4.6 特征选择与分析特征

用 permutation importance 与 Pearson 相关性矩阵（`reports/feature_correlation.csv`）做初步筛选；"区域均价偏离度"以 `reports/district_price_gap.csv` 输出为**分析特征**，不入模，避免把目标变换重复喂给模型造成泄漏。房龄因房天下列表页缺失、装修同理，未进入主模型，作为数据源局限性说明。
![图 5 特征重要性](reports/figures/feature_importance.png)

**图 5** 特征重要性 Top 12（来源：`reports/figures/feature_importance.png`）

![图 6 消融实验对比](reports/figures/ablation.png)

**图 6** 朝向特征消融实验对比（来源：`reports/figures/ablation.png`）

### 4.7 Q4 分组误差分析（哪类房源误差更大）

基于测试集预测（`models/artifacts/grouped_errors.csv`）按价格段与朝向分组：高价段（84 条）RMSE 为 21987 元/㎡、MAE 16607 元/㎡，约为低价段（84 条，RMSE 5419 元/㎡）的 4 倍，且偏差 −12658 元/㎡，说明高价房源被系统性低估，是主要误差来源；中价段 RMSE 9094 元/㎡。按朝向分组，南向样本最多（181 条），RMSE 14139 元/㎡；东南（26 条）9762 元/㎡；北（14 条）5409 元/㎡；西南、东、西北、东北样本仅 4–13 条，RMSE 在 3897–22899 元/㎡ 间波动。房龄在主样本全缺，无法做"老房/新房"分组；小样本朝向的分组结果只作探索性参考，不构成"某朝向更易预测"的结论。

---

## 5 可视化展示

本地版（FastAPI，答辩主用）与 Pages 静态版共用 `web/frontend/`，共 **6 个区块**：数据概况、预处理前后对比、朝向分析、模型结果、**字段分析**、交互预测，合计 **17 张 ECharts 图**[4]：站点来源环图、区县样本量、清洗步骤、完整率前后对比、朝向样本量、朝向溢价森林图、分区县溢价、朝向箱线图、模型对比、特征重要性、消融实验、敏感性对比、真实值 vs 预测值散点图，以及字段完整率前后、字段数值相关性、字段类型构成、类别字段取值 Top5。预测表单在本地调用 `/api/predict`，静态版用导出的 Ridge 系数在浏览器计算；本地版实测（天河区 90㎡、南、中楼层、3 室 2 厅）返回 39823 元/㎡，静态版按同一输入口径在浏览器计算，以现场系统输出为准。视觉采用浅色拟物（neumorphism）风格，导航胶囊与按钮带磁吸吸附动画，区块滚动吸附。另提供 `fallback.html` 纯 HTML + CSS 保底版，在 JS / ECharts / 网络异常时展示同一份真实数据。截图取自实际运行系统，与现场一致。

![图 7 本地动态版：数据概况](reports/figures/web_local_overview.png)

**图 7 本地动态版：数据概况**（来源：`reports/figures/web_local_overview.png`）

![图 8 本地动态版：预处理前后对比（一）](reports/figures/web_local_preprocessing_1.png)

**图 8 本地动态版：预处理前后对比（一）**（来源：`reports/figures/web_local_preprocessing_1.png`）

![图 8 本地动态版：预处理前后对比（二）](reports/figures/web_local_preprocessing_2.png)

**图 8 本地动态版：预处理前后对比（二）**（来源：`reports/figures/web_local_preprocessing_2.png`）

![图 9 本地动态版：朝向分析](reports/figures/web_local_orientation.png)

**图 9 本地动态版：朝向分析**（来源：`reports/figures/web_local_orientation.png`）

![图 10 本地动态版：模型结果](reports/figures/web_local_model.png)

**图 10 本地动态版：模型结果**（来源：`reports/figures/web_local_model.png`）

![图 11 本地动态版：字段分析](reports/figures/web_local_fields.png)

**图 11 本地动态版：字段分析**（来源：`reports/figures/web_local_fields.png`）

![图 12 本地动态版：交互预测](reports/figures/web_local_predict.png)

**图 12 本地动态版：交互预测**（来源：`reports/figures/web_local_predict.png`）

![图 13 Pages 静态版：数据概况](reports/figures/web_pages_static_overview.png)

**图 13 Pages 静态版：数据概况**（来源：`reports/figures/web_pages_static_overview.png`）

**图表清单**：图 1 缺失值处理前后对比；图 2 异常值箱线图；图 3 真实值 vs 预测值散点图；图 4 朝向溢价森林图；图 5 特征重要性 Top12；图 6 消融实验对比；图 7–图 12 本地动态版六个区块；图 13 Pages 静态版数据概况。

---

## 6 总结与展望

完成三站采集与全链路工程；清洗留痕、缺失显式化、异常只标记；朝向衍生 One-Hot + 二值 + 频次编码；主模型达标；如实报告"朝向未发现显著溢价"与"无预测增量"。局限：房天下列表页不展示建成年份与装修，主样本房龄/装修全缺，无法作为控制变量；链家/贝壳仅首页样本；多重比较未做 FDR 校正。后续可补详情页采集房龄、加小区固定效应。

---

## 参考文献

本报告引用的课程大纲、工具文档与统计方法文献如下。

[1] 中国人民大学. 《数据预处理》课程项目考核大纲[Z]. 2026.
[2] Scikit-learn Developers. scikit-learn 1.9 Documentation[EB/OL]. https://scikit-learn.org/stable/.
[3] Seabold S, Perktold J. Statsmodels: Econometric and Statistical Modeling with Python[C]//Proceedings of the 9th Python in Science Conference. 2010: 92-98.
[4] Apache Software Foundation. Apache ECharts 5 Documentation[EB/OL]. https://echarts.apache.org/zh/index.html.

---

## 附录

附录给出个人贡献、AI 使用声明和运行说明。

### A. 个人贡献

个人负责内容与对应代码路径如下表所示。

| 成员 | 负责内容 | 代码路径 |
|---|---|---|
| 蒙品华 | 房天下/链家/贝壳三站采集与人工验证、限速/日志/落盘与合规核验、项目框架设计、Web 设计与前端实现、答辩技术讲解 | `crawler/`、`pipeline/`、`models/`、`web/frontend/` |

补充交付物：`data/db/schema.sql`（数据库建表脚本）、`config/settings.example.yaml`（采集配置模板）、`reports/full_sample_metrics.json`、`reports/feature_correlation.csv`、`reports/district_price_gap.csv`。

### B. AI 使用声明

AI 作为"比脚本更聪明的脚本"辅助：使用无头浏览器（如 Playwright）探测目标网站公开页面结构、定位字段，编写/整理采集爬虫脚本，并生成/整理清洗、建模与前端代码，撰写报告草稿，检查测试与文档一致性。代码部分由 AI 辅助编写完成；三站采集均由蒙品华（房天下、链家、贝壳）人工启动、验证并处置阻断。所有结论、数字与图表均来自真实运行产物，由本人复核。未使用 AI 生成虚构数据或截图。

### C. 运行说明

```powershell
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe -m pipeline.clean --day 2026-11-10
.\.venv\Scripts\python.exe -m pipeline.features
.\.venv\Scripts\python.exe -m models.train
.\.venv\Scripts\python.exe -m models.evaluate
.\.venv\Scripts\python.exe -m models.premium
.\.venv\Scripts\python.exe scripts\export_static.py
.\.venv\Scripts\python.exe scripts\run_web.py
.\.venv\Scripts\python.exe -m pytest -q
```

仓库：https://github.com/kwacheery/house-price-orientation-analysis-2026
Pages：https://kwacheery.github.io/house-price-orientation-analysis-2026/
