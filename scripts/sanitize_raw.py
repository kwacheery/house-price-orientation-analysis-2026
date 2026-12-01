"""发布前对 raw JSONL 做最小必要脱敏。

只掩盖可能定位到具体住户的信息（手机号、座机、微信/QQ、门牌号、楼栋/单元号），
不改动价格、面积、朝向、区县等分析字段。默认只统计，不写文件；加 ``--apply`` 才覆盖。

用法：

    python scripts/sanitize_raw.py --root data/raw
    python scripts/sanitize_raw.py --root data/raw --apply
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

PATTERNS = (
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "[手机号]"),
    ("座机", re.compile(r"(?<!\d)0\d{2,3}-?\d{7,8}(?!\d)"), "[座机]"),
    ("微信或QQ", re.compile(r"(?:微信|微信同号|QQ|qq|VX|vx)[:：]?\s*[A-Za-z0-9_-]{5,20}"), "[联系方式]"),
    ("门牌号", re.compile(r"([\u4e00-\u9fa5]{1,12}(?:路|街|大道|巷|弄|村)\s*)\d{1,4}(\s*号)"), r"\1**\2"),
    ("楼栋单元", re.compile(r"(?<!\d)(\d{1,3})(\s*(?:栋|幢|单元|号楼))"), r"**\2"),
)


def sanitize_text(text: str, counts: Counter[str]) -> str:
    """按规则掩盖敏感片段并累计各类命中次数。"""
    for label, pattern, replacement in PATTERNS:
        text, hits = pattern.subn(replacement, text)
        if hits:
            counts[label] += hits
    return text


def sanitize_record(record: dict[str, Any], counts: Counter[str]) -> dict[str, Any]:
    """只处理字符串值，数值与布尔字段保持原样。"""
    return {
        key: sanitize_text(value, counts) if isinstance(value, str) else value
        for key, value in record.items()
    }


def process(root: Path, apply: bool) -> Counter[str]:
    totals: Counter[str] = Counter()
    for path in sorted(root.rglob("*.jsonl")):
        lines = path.read_text(encoding="utf-8").splitlines()
        sanitized: list[str] = []
        changed = False
        for line in lines:
            record = json.loads(line)
            before = sanitize_record(record, Counter())  # 仅用于判断是否变化
            clean = sanitize_record(record, totals)
            sanitized.append(json.dumps(clean, ensure_ascii=False))
            changed = changed or before != record
        if apply and changed:
            path.write_text("\n".join(sanitized) + "\n", encoding="utf-8")
    return totals


def main() -> int:
    parser = argparse.ArgumentParser(description="raw JSONL 发布前脱敏")
    parser.add_argument("--root", type=Path, default=Path("data/raw"), help="raw 目录")
    parser.add_argument("--apply", action="store_true", help="写入脱敏结果（默认只统计）")
    args = parser.parse_args()

    counts = process(args.root, args.apply)
    action = "已脱敏" if args.apply else "待脱敏（未写入）"
    print(action, dict(counts) or "未发现敏感信息")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
