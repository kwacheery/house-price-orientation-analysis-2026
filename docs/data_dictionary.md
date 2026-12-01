# 数据字典：原始字段 → 清洗字段

> 对应清洗版本 `w2-v1`、特征版本 `w3-v1`。
> 清洗字段共 **48** 列，顺序与 `data/processed/clean.csv` 一致：
> `crawler.parse.FIELD_ORDER`（30 列站点原始字段）+ `pipeline.clean.EXTRA_FIELDS`（18 列清洗派生/标记字段）。
> Web 看板的“05 字段”区块直接读取本字典的元数据，并叠加真实完整率与脱敏样本统计。

## 1. 统计口径与数据来源

| 统计项 | 来源 | 说明 |
|---|---|---|
| 清洗前完整率 | `reports/pilot_w1_fields.csv` | 按 `fang` / `lianjia` / `beike` 分站点，并给出按样本量加权的总体值 |
| 清洗后完整率 | `reports/preprocessing_summary.json` → `completeness` | 3302 条清洗输出的全量统计 |
| 取值分布 / 数值摘要 / Pearson 相关 | `data/samples/*.csv` | 每站 60 条脱敏样本，共 180 条；仅作探索性展示，不替代主样本建模结论 |
| 是否入模 | `docs/feature_dictionary.md`、`web/frontend/data/static_model.json` | 主样本广州房天下的 40 个入模特征 |

字段元数据的唯一代码来源是 `models/field_analysis.py` 的 `_FIELD_ROWS`，Web 本地版与 Pages 静态版共用，避免两处字典不一致。

## 2. 站点原始字段（`FIELD_ORDER`，30 列）

| 字段 | 分组 | 类型 | 含义 / 口径 | 是否入模 | 缺失处理 |
|---|---|---|---|---|---|
| `source` | 来源与位置 | 文本 | 采集站点：fang / lianjia / beike | 否 | 必填 |
| `source_id` | 来源与位置 | 文本 | 站点内房源编号 | 否 | 必填 |
| `city` | 来源与位置 | 文本 | 城市中文名 | 否 | 必填 |
| `city_code` | 来源与位置 | 文本 | 城市代码，如 gz | 否 | 必填 |
| `district` | 来源与位置 | 类别 | 区县；广州链家用小区/板块映射补全（`district_source` 记录来源） | 是（One-Hot） | 缺失设“未知”类 |
| `plate` | 来源与位置 | 类别 | 板块，高基数类别 | 是（频次编码） | 缺失设“未知” |
| `community` | 来源与位置 | 类别 | 小区，高基数类别；不做 Target Encoding | 是（频次编码） | 缺失设“未知小区” |
| `title` | 房源标识 | 文本 | 房源标题；脱敏样本已去除可定位信息 | 否 | 必填 |
| `url` | 房源标识 | 文本 | 房源详情链接 | 否 | 必填 |
| `layout` | 户型与面积 | 文本 | 原始户型文本，如 3室2厅 | 否 | 缺失设“未知” |
| `rooms` | 户型与面积 | 数值 | 由 `layout` 解析出的室数 | 是 | 缺失加 `rooms_missing` 标记 |
| `halls` | 户型与面积 | 数值 | 由 `layout` 解析出的厅数 | 是 | 缺失设“未知” |
| `bathrooms` | 户型与面积 | 数值 | 由 `layout` 解析出的卫数；房天下样本全缺，零方差剔除 | 否 | 缺失设“未知” |
| `area` | 户型与面积 | 数值 | 建筑面积（㎡），单价重算分母 | 是（含 `log_area`） | 缺失则无法重算单价 |
| `orientation_raw` | 朝向 | 文本 | 朝向原文，如“南北向” | 否 | 缺失设“未知” |
| `orientation` | 朝向 | 类别 | 标准化朝向：8 方位 + 南北 / 东西 | 否（经 `orientation_main` 入模） | 缺失设“未知” |
| `floor_raw` | 楼层与房龄 | 文本 | 楼层原文，如“高层（共27层）” | 否 | 缺失设“未知” |
| `floor_level` | 楼层与房龄 | 有序 | 低 / 中 / 高 / 未知 | 是（`floor_level_code`） | 缺失设“未知” |
| `total_floors` | 楼层与房龄 | 数值 | 总层数 | 是 | 缺失设“未知” |
| `build_year` | 楼层与房龄 | 数值 | 建成年份；房天下列表页不展示 | 否 | 缺失设“未知” |
| `decoration` | 装修与建筑 | 有序 | 毛坯 / 简装 / 精装 / 豪装 / 未知 | 否（主样本全缺，剔除） | 缺失设“未知” |
| `elevator` | 装修与建筑 | 类别 | 电梯；全站均无此字段 | 否（明确不入模） | 缺失设“未知” |
| `building_type` | 装修与建筑 | 类别 | 板楼 / 塔楼 / 别墅等 | 是（One-Hot） | 缺失设“未知”类 |
| `total_price` | 价格 | 数值 | 总价（万元） | 否（目标分母） | 缺失则无法重算单价 |
| `unit_price` | 价格 | 数值 | 重算单价 = 总价 × 10000 / 面积（元/㎡） | 否（评估目标） | 由总价与面积推导 |
| `unit_price_calc` | 价格 | 数值 | 站点展示的重算单价 | 否 | 保留原值 |
| `unit_price_mismatch` | 价格 | 标记 | 展示值与重算值不一致 | 否 | 保留原值并标记 |
| `page` | 房源标识 | 数值 | 采集页码 | 否 | 必填 |
| `list_url` | 房源标识 | 文本 | 采集列表页链接 | 否 | 必填 |
| `crawl_time` | 房源标识 | 文本 | 采集时间（ISO 8601） | 否 | 必填 |

## 3. 清洗派生与标记字段（`EXTRA_FIELDS`，18 列）

| 字段 | 分组 | 类型 | 含义 / 口径 | 是否入模 | 缺失处理 |
|---|---|---|---|---|---|
| `district_source` | 来源与位置 | 类别 | 区县来源：site / community_map / plate_map / missing | 否 | 必填标记 |
| `unit_price_raw` | 价格 | 数值 | 站点展示的原始单价 | 否 | 保留原值 |
| `unit_price_suspect` | 价格 | 标记 | 展示值与重算值偏差 >5%（43 条），样本保留 | 否 | 保留原值并标记 |
| `orientation_main` | 朝向 | 类别 | 主朝向，溢价回归的类别变量 | 是（One-Hot） | 缺失设“未知”类 |
| `is_south` | 朝向 | 标记 | 主朝向是否为南 | 是 | 缺失记 0 |
| `is_south_north` | 朝向 | 标记 | 是否同时含南与北 | 是 | 缺失记 0 |
| `orientation_count` | 朝向 | 数值 | 朝向方向数量 | 是 | 缺失记 0 |
| `orientation_missing` | 朝向 | 标记 | 朝向缺失标记 | 是 | 缺失记 1 |
| `age` | 楼层与房龄 | 数值 | 采集年份 − 建成年份；主样本全缺 | 否 | 缺失加 `age_missing` 标记 |
| `age_missing` | 楼层与房龄 | 标记 | 建成年份缺失标记 | 否 | 主样本恒为 1，被剔除 |
| `floor_ratio` | 楼层与房龄 | 数值 | 楼层比例：低 0.15 / 中 0.5 / 高 0.85 | 是 | 缺失记 0 |
| `is_villa` | 装修与建筑 | 标记 | 别墅 / 独栋 / 大平层标记（143 条），只标记不删除 | 否（敏感性分析） | 缺失记 0 |
| `is_outlier` | 质量与去重 | 标记 | IQR + 规则异常标记（152 条），只标记不删除 | 否（敏感性分析） | 缺失记 0 |
| `outlier_reason` | 质量与去重 | 文本 | 异常判定原因 | 否 | 无异常为空 |
| `cross_source_dup` | 质量与去重 | 标记 | 跨平台重复标记（5 条） | 否 | 缺失记 0 |
| `dup_of_url` | 质量与去重 | 文本 | 重复所指向的原始 URL | 否 | 非重复为空 |
| `model_keep` | 质量与去重 | 标记 | 建模可用；当前仅跨平台重复为 0 | 否（样本筛选） | 默认 1 |
| `clean_version` | 质量与去重 | 文本 | 清洗版本号 w2-v1 | 否 | 必填 |

## 4. 口径提醒

- `model_keep=0` 只代表跨平台重复，**不代表异常值已删除**；异常值与别墅均只做标记。
- 电梯 `elevator` 全为“未知”，房龄 `age` 与装修 `decoration` 在广州房天下主样本中全缺，均不作为主特征。
- 单价统一使用重算值 `unit_price`，原始展示值保留在 `unit_price_raw`；偏差 >5% 标记 `unit_price_suspect` 而不删样本。
- 40 个入模特征的完整编码说明见 [`docs/feature_dictionary.md`](feature_dictionary.md)。
