"""单价清洗前后对比：站点展示单价 vs 重算单价。

单价是清洗口径的核心之一：``clean.py`` 按 ``unit_price = total_price × 10000 / area``
重算，并与站点展示单价（raw 中的 ``unit_price``）比较，偏差 >5% 的样本保留原值、
只标记 ``unit_price_suspect=1``。本模块从脱敏 raw 快照直接还原这份对比，供本地
FastAPI 与 Pages 静态版共用，不改动清洗流水线。

输出为采样后的散点（正常点每站最多 160 条 + 全部偏差点），控制静态 JSON 体积。
采样使用固定随机种子，保证双形态数字一致、可复现。

用法：

    python -c "from models.price_comparison import compute_price_comparison; print(compute_price_comparison()['suspect_count'])"
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SOURCES = ("fang", "lianjia", "beike")
SOURCE_INDEX = {source: index for index, source in enumerate(SOURCES)}
THRESHOLD = 0.05
SAMPLE_PER_SOURCE = 160
SEED = 42


def _iter_records():
    """遍历三站脱敏 raw 快照，产出 (source, record) 元组。"""
    for source in SOURCES:
        for path in sorted((RAW_DIR / source).glob("*/*.jsonl")):
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if line:
                        yield source, json.loads(line)


def compute_price_comparison() -> dict[str, Any]:
    """汇总展示单价与重算单价的对比散点、偏差统计与分站点计数。"""
    pairs: list[tuple[str, float, float, float]] = []
    by_source: dict[str, dict[str, int]] = {
        source: {"pairs": 0, "suspects": 0} for source in SOURCES
    }

    for source, record in _iter_records():
        try:
            shown = float(record.get("unit_price"))
            total = float(record.get("total_price"))
            area = float(record.get("area"))
        except (TypeError, ValueError):
            continue
        if not (shown > 0 and total > 0 and area > 0):
            continue
        recalculated = total * 10000.0 / area
        deviation = (recalculated - shown) / shown
        if not (math.isfinite(recalculated) and math.isfinite(deviation)):
            continue
        pairs.append((source, shown, recalculated, deviation))
        by_source[source]["pairs"] += 1
        if abs(deviation) > THRESHOLD:
            by_source[source]["suspects"] += 1

    if not pairs:
        return {"available": False, "reason": "缺少 data/raw 快照中的单价记录"}

    suspects = [pair for pair in pairs if abs(pair[3]) > THRESHOLD]
    normal = [pair for pair in pairs if abs(pair[3]) <= THRESHOLD]

    rng = random.Random(SEED)
    sampled: list[tuple[str, float, float, float]] = []
    for source in SOURCES:
        group = [pair for pair in normal if pair[0] == source]
        rng.shuffle(group)
        sampled.extend(group[:SAMPLE_PER_SOURCE])
    sampled.extend(suspects)
    sampled.sort(key=lambda pair: (pair[0], pair[1]))

    points = [
        [
            round(shown),
            round(recalculated),
            round(deviation, 4),
            SOURCE_INDEX[source],
            1 if abs(deviation) > THRESHOLD else 0,
        ]
        for source, shown, recalculated, deviation in sampled
    ]

    return {
        "available": True,
        "threshold": THRESHOLD,
        "total_pairs": len(pairs),
        "suspect_count": len(suspects),
        "suspect_rate": round(len(suspects) / len(pairs), 4),
        "max_abs_deviation": round(max(abs(pair[3]) for pair in pairs), 4),
        "sources": list(SOURCES),
        "by_source": by_source,
        "points": points,
        "note": (
            "展示单价来自站点挂牌，重算单价 = 总价 × 10000 / 面积；"
            "偏差 >5% 的样本保留原值并标记 unit_price_suspect，不做删除。"
        ),
    }
