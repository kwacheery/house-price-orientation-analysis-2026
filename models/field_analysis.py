"""字段分析：清洗字段字典 + 真实缺失率、脱敏样本分布与探索性相关性。

数据全部来自已入库的真实产物：

- ``reports/pilot_w1_fields.csv``：各站点原始字段完整率；
- ``reports/preprocessing_summary.json``：清洗后完整率与清洗口径；
- ``data/samples/{source}_sample.csv``：每站 60 条脱敏样本，用于取值分布与相关性。

样本统计仅作探索性展示，不替代主样本建模结论。
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = PROJECT_ROOT / "reports"
SAMPLE_DIR = PROJECT_ROOT / "data" / "samples"

SOURCES = ("fang", "lianjia", "beike")

# 字段字典：字段、分组、类型、原始字段、含义/口径、是否入模、缺失处理。
# 与 crawler.parse.FIELD_ORDER + pipeline.clean.EXTRA_FIELDS 的 48 列保持一致。
_FIELD_ROWS = (
    # --- crawler.parse.FIELD_ORDER：站点原始字段 ---
    ("source", "来源与位置", "文本", "source", "采集站点：fang / lianjia / beike", "否", "必填"),
    ("source_id", "来源与位置", "文本", "source_id", "站点内房源编号", "否", "必填"),
    ("city", "来源与位置", "文本", "city", "城市中文名", "否", "必填"),
    ("city_code", "来源与位置", "文本", "city_code", "城市代码，如 gz", "否", "必填"),
    ("district", "来源与位置", "类别", "district / 映射补全", "区县；广州链家用小区/板块映射补全", "是（One-Hot）", "缺失设“未知”类"),
    ("plate", "来源与位置", "类别", "plate", "板块，高基数类别", "是（频次编码）", "缺失设“未知”"),
    ("community", "来源与位置", "类别", "community", "小区，高基数类别；不做 Target Encoding", "是（频次编码）", "缺失设“未知小区”"),
    ("title", "房源标识", "文本", "title", "房源标题，脱敏样本中已去除可定位信息", "否", "必填"),
    ("url", "房源标识", "文本", "url", "房源详情链接", "否", "必填"),
    ("layout", "户型与面积", "文本", "layout", "原始户型文本，如 3室2厅", "否", "缺失设“未知”"),
    ("rooms", "户型与面积", "数值", "rooms", "解析出的室数", "是", "缺失加 rooms_missing 标记"),
    ("halls", "户型与面积", "数值", "halls", "解析出的厅数", "是", "缺失设“未知”"),
    ("bathrooms", "户型与面积", "数值", "bathrooms", "解析出的卫数；房天下样本全缺，零方差剔除", "否", "缺失设“未知”"),
    ("area", "户型与面积", "数值", "area", "建筑面积（㎡），单价重算分母", "是（含 log_area）", "缺失则无法重算单价"),
    ("orientation_raw", "朝向", "文本", "orientation_raw", "朝向原文，如“南北向”", "否", "缺失设“未知”"),
    ("orientation", "朝向", "类别", "orientation", "标准化朝向（8 方位 + 南北/东西）", "否", "缺失设“未知”"),
    ("floor_raw", "楼层与房龄", "文本", "floor_raw", "楼层原文，如“高层（共27层）”", "否", "缺失设“未知”"),
    ("floor_level", "楼层与房龄", "有序", "floor_level", "低 / 中 / 高 / 未知", "是（序号编码）", "缺失设“未知”"),
    ("total_floors", "楼层与房龄", "数值", "total_floors", "总层数", "是", "缺失设“未知”"),
    ("build_year", "楼层与房龄", "数值", "build_year", "建成年份；房天下列表页不展示", "否", "缺失设“未知”"),
    ("decoration", "装修与建筑", "有序", "decoration", "毛坯 / 简装 / 精装 / 豪装 / 未知", "否", "缺失设“未知”"),
    ("elevator", "装修与建筑", "类别", "elevator", "电梯；全站均无此字段", "否（明确不入模）", "缺失设“未知”"),
    ("building_type", "装修与建筑", "类别", "building_type", "板楼 / 塔楼 / 别墅等", "是（One-Hot）", "缺失设“未知”类"),
    ("total_price", "价格", "数值", "total_price", "总价（万元）", "否（目标分母）", "缺失则无法重算单价"),
    ("unit_price", "价格", "数值", "unit_price", "重算单价 = 总价 × 10000 / 面积（元/㎡）", "否（评估目标）", "由总价与面积推导"),
    ("unit_price_calc", "价格", "数值", "unit_price_calc", "站点展示的重算单价", "否", "保留原值"),
    ("unit_price_mismatch", "价格", "标记", "unit_price_mismatch", "展示值与重算值不一致", "否", "保留原值并标记"),
    ("page", "房源标识", "数值", "page", "采集页码", "否", "必填"),
    ("list_url", "房源标识", "文本", "list_url", "采集列表页链接", "否", "必填"),
    ("crawl_time", "房源标识", "文本", "crawl_time", "采集时间（ISO 8601）", "否", "必填"),
    # --- pipeline.clean.EXTRA_FIELDS：清洗派生字段与标记 ---
    ("district_source", "来源与位置", "类别", "清洗派生", "区县来源：site / community_map / plate_map / missing", "否", "必填标记"),
    ("unit_price_raw", "价格", "数值", "清洗派生", "站点展示的原始单价", "否", "保留原值"),
    ("unit_price_suspect", "价格", "标记", "清洗派生", "偏差 >5% 标记（43 条），样本保留", "否", "保留原值并标记"),
    ("orientation_main", "朝向", "类别", "清洗派生", "主朝向，溢价回归的类别变量", "是（One-Hot）", "缺失设“未知”类"),
    ("is_south", "朝向", "标记", "清洗派生", "主朝向是否为南", "是", "缺失记 0"),
    ("is_south_north", "朝向", "标记", "清洗派生", "是否同时含南与北", "是", "缺失记 0"),
    ("orientation_count", "朝向", "数值", "清洗派生", "朝向方向数量", "是", "缺失记 0"),
    ("orientation_missing", "朝向", "标记", "清洗派生", "朝向缺失标记", "是", "缺失记 1"),
    ("age", "楼层与房龄", "数值", "清洗派生", "采集年份 − 建成年份；主样本全缺", "否", "缺失加 age_missing 标记"),
    ("age_missing", "楼层与房龄", "标记", "清洗派生", "建成年份缺失标记", "否", "主样本恒为 1，剔除"),
    ("floor_ratio", "楼层与房龄", "数值", "清洗派生", "楼层比例：低 0.15 / 中 0.5 / 高 0.85", "是", "缺失记 0"),
    ("is_villa", "装修与建筑", "标记", "清洗派生", "别墅/独栋/大平层标记，只标记不删除", "否（敏感性分析）", "缺失记 0"),
    ("is_outlier", "质量与去重", "标记", "清洗派生", "IQR + 规则异常标记（152 条），只标记不删除", "否（敏感性分析）", "缺失记 0"),
    ("outlier_reason", "质量与去重", "文本", "清洗派生", "异常判定原因", "否", "无异常为空"),
    ("cross_source_dup", "质量与去重", "标记", "清洗派生", "跨平台重复标记（5 条）", "否", "缺失记 0"),
    ("dup_of_url", "质量与去重", "文本", "清洗派生", "重复所指向的原始 URL", "否", "非重复为空"),
    ("model_keep", "质量与去重", "标记", "清洗派生", "建模可用；当前仅跨平台重复为 0", "否（样本筛选）", "默认 1"),
    ("clean_version", "质量与去重", "文本", "清洗派生", "清洗版本号 w2-v1", "否", "必填"),
)

NUMERIC_SAMPLE_FIELDS = (
    "area", "rooms", "halls", "total_floors", "total_price", "unit_price", "unit_price_calc",
)
CATEGORY_SAMPLE_FIELDS = ("district", "orientation", "floor_level", "building_type", "layout")


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8-sig")


def _round(value: Any, digits: int = 4) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number, digits) if math.isfinite(number) else None


def _raw_completeness() -> dict[str, dict[str, Any]]:
    """原始字段完整率：按站点与加权总体两份口径。"""
    frame = _read_csv(REPORT_DIR / "pilot_w1_fields.csv")
    if frame.empty:
        return {}
    result: dict[str, dict[str, Any]] = {}
    for field, group in frame.groupby("field", sort=False):
        by_source = {
            str(row.source): _round(row.rate)
            for row in group.itertuples()
            if str(row.source) in SOURCES
        }
        count = float(group["count"].sum())
        total = float(group["total"].sum())
        result[str(field)] = {
            "overall": _round(count / total) if total else None,
            "by_source": by_source,
        }
    return result


def _sample_stats(frame: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """脱敏样本上的取值分布与数值摘要。"""
    stats: dict[str, dict[str, Any]] = {}
    if frame.empty:
        return stats

    for field in NUMERIC_SAMPLE_FIELDS + CATEGORY_SAMPLE_FIELDS:
        if field not in frame.columns:
            continue
        series = frame[field]
        distinct = int(series.nunique(dropna=True))
        item: dict[str, Any] = {
            "count": int(series.notna().sum()),
            "distinct": distinct,
            "top": [],
        }
        if field in NUMERIC_SAMPLE_FIELDS:
            numeric = pd.to_numeric(series, errors="coerce").dropna()
            if not numeric.empty:
                item.update(
                    min=_round(numeric.min(), 2),
                    median=_round(numeric.median(), 2),
                    max=_round(numeric.max(), 2),
                )
        else:
            counts = series.dropna().astype(str).value_counts().head(5)
            item["top"] = [
                {"value": str(value), "count": int(count)} for value, count in counts.items()
            ]
        stats[field] = item

    correlations: list[dict[str, Any]] = []
    target = pd.to_numeric(frame.get("unit_price"), errors="coerce") if "unit_price" in frame.columns else None
    if target is not None:
        for field in NUMERIC_SAMPLE_FIELDS:
            if field == "unit_price" or field not in frame.columns:
                continue
            values = pd.to_numeric(frame[field], errors="coerce")
            paired = pd.concat([values, target], axis=1).dropna()
            if len(paired) < 20 or paired.iloc[:, 0].nunique() < 2:
                continue
            coefficient = _round(paired.iloc[:, 0].corr(paired.iloc[:, 1]), 3)
            if coefficient is not None:
                correlations.append({"field": field, "corr": coefficient, "n": len(paired)})
    correlations.sort(key=lambda item: abs(item["corr"]), reverse=True)
    stats["__correlations__"] = {"correlations": correlations}
    return stats


def compute_field_analysis() -> dict[str, Any]:
    """汇总字段字典与真实统计，供本地 API 与 Pages 静态版共用。"""
    prep = _read_json(REPORT_DIR / "preprocessing_summary.json")
    completeness = prep.get("completeness", {})
    if not completeness:
        return {"available": False, "reason": "缺少 reports/preprocessing_summary.json"}

    raw = _raw_completeness()
    samples = [
        _read_csv(SAMPLE_DIR / f"{source}_sample.csv")
        for source in SOURCES
    ]
    samples = [frame for frame in samples if not frame.empty]
    sample_frame = pd.concat(samples, ignore_index=True) if samples else pd.DataFrame()
    stats = _sample_stats(sample_frame)

    fields: list[dict[str, Any]] = []
    for name, group, dtype, raw_field, meaning, model, missing_policy in _FIELD_ROWS:
        after = completeness.get(name, {})
        raw_item = raw.get(name, {})
        sample_item = stats.get(name, {})
        fields.append(
            {
                "field": name,
                "group": group,
                "dtype": dtype,
                "raw_field": raw_field,
                "meaning": meaning,
                "model": model,
                "missing_policy": missing_policy,
                "before": raw_item.get("overall"),
                "before_by_source": raw_item.get("by_source", {}),
                "after": _round(after.get("rate")),
                "sample_count": sample_item.get("count", 0),
                "sample_distinct": sample_item.get("distinct", 0),
                "sample_top": sample_item.get("top", []),
                "sample_min": sample_item.get("min"),
                "sample_median": sample_item.get("median"),
                "sample_max": sample_item.get("max"),
            }
        )

    ranking = sorted(
        (
            {
                "field": item["field"],
                "before": item["before"],
                "after": item["after"],
                "gap": _round((item["before"] or 0) - (item["after"] or 0)),
            }
            for item in fields
            if item["after"] is not None and item["after"] < 0.999
        ),
        key=lambda item: (item["after"] is None, item["after"]),
    )

    return {
        "available": True,
        "generated_at": prep.get("generated_at", ""),
        "clean_version": prep.get("clean_version", ""),
        "raw_rows": prep.get("raw", {}).get("lines", 0),
        "clean_rows": prep.get("rows", 0),
        "sample_rows": len(sample_frame),
        "sample_note": "取值分布与相关性基于每站 60 条脱敏样本，仅作探索性展示；缺失率来自全量清洗报告。",
        "field_count": len(fields),
        "derived_count": sum(1 for row in _FIELD_ROWS if row[3] == "清洗派生"),
        "model_count": sum(1 for row in _FIELD_ROWS if row[5].startswith("是")),
        "dtype_counts": [
            {"dtype": dtype, "count": count}
            for dtype, count in Counter(row[2] for row in _FIELD_ROWS).most_common()
        ],
        "fields": fields,
        "missing_ranking": ranking[:14],
        "category_distributions": {
            field: stats[field]["top"]
            for field in CATEGORY_SAMPLE_FIELDS
            if stats.get(field, {}).get("top")
        },
        "correlations": stats.get("__correlations__", {}).get("correlations", []),
    }
