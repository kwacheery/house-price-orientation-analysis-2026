"""Web 层测试：接口函数、静态导出与预测特征映射（不依赖 HTTP 客户端）。"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from models.predict import build_feature_vector, effective_ridge_coefficients, load_context
from models.price_comparison import compute_price_comparison
from scripts import export_static
from web.backend.app import (
    PredictRequest,
    fallback,
    fields,
    model_importance,
    model_metrics,
    model_predictions,
    orientation,
    overview,
    predict,
    preprocessing,
    price_comparison,
)


def test_overview_reads_real_pipeline_numbers():
    data = overview()
    assert data["available"] is True
    assert data["totals"]["raw"] == 3326
    assert data["totals"]["clean"] == 3302
    assert data["totals"]["main_sample"] == 1251
    assert data["totals"]["train"] + data["totals"]["test"] == 1251
    assert len(data["sources"]) == 3


def test_preprocessing_endpoint():
    data = preprocessing()
    assert data["available"] is True
    assert data["clean_version"] == "w2-v1"
    assert len(data["summary"]) >= 10
    assert "orientation" in data["missing"]
    assert data["outliers"]["rows"] == 152
    # 预处理可视化所需的结构化数据（来源、区县补全、异常原因、朝向标准化、标记计数）
    assert data["sources"] == {"fang": 1251, "lianjia": 1032, "beike": 1019}
    assert data["district_sources"]["site"] == 2275
    assert data["outliers"]["reasons"]["unit_price_iqr"] == 145
    assert data["orientation_dist"]["南北"] == 1071
    assert data["orientation_main_dist"]["南"] == 2536
    assert data["villas"] == 143
    assert data["unit_price_suspect"] == 43
    assert data["cross_source_dup"] == 5


def test_price_comparison_endpoint():
    """单价清洗前后对比：展示单价 vs 重算单价，43 条偏差标记全部来自房天下。"""
    data = price_comparison()
    assert data["available"] is True
    assert data["total_pairs"] == 3326
    assert data["suspect_count"] == 43
    assert data["suspect_rate"] == pytest.approx(43 / 3326, abs=1e-4)
    assert data["by_source"]["fang"]["suspects"] == 43
    assert data["by_source"]["lianjia"]["suspects"] == 0
    assert data["by_source"]["beike"]["suspects"] == 0
    assert len(data["points"]) > 0
    assert sum(1 for point in data["points"] if point[4]) == 43
    assert all(len(point) == 5 for point in data["points"])
    assert data == compute_price_comparison()


def test_fields_endpoint_returns_dictionary_and_real_stats():
    data = fields()
    assert data["available"] is True
    assert data["field_count"] == 48
    assert data["derived_count"] > 0
    assert data["model_count"] > 0
    assert len(data["fields"]) == 48
    assert {item["field"] for item in data["fields"]} >= {"area", "orientation_main", "model_keep"}
    assert data["clean_rows"] == 3302
    assert data["sample_rows"] == 180

    area = next(item for item in data["fields"] if item["field"] == "area")
    assert area["after"] == 1.0
    assert area["before_by_source"]["fang"] == 1.0
    assert area["sample_count"] > 0

    district = next(item for item in data["fields"] if item["field"] == "district")
    assert district["before"] < district["after"]
    assert data["missing_ranking"][0]["after"] <= data["missing_ranking"][-1]["after"]
    assert any(item["field"] == "total_price" for item in data["correlations"])
    assert data["category_distributions"]["floor_level"]


def test_field_dictionary_matches_clean_field_order():
    from crawler.parse import FIELD_ORDER
    from pipeline.clean import EXTRA_FIELDS

    names = [item["field"] for item in fields()["fields"]]
    assert names == FIELD_ORDER + EXTRA_FIELDS


def test_orientation_endpoint():
    data = orientation()
    assert data["available"] is True
    assert len(data["distribution"]) >= 8
    assert len(data["premium"]) >= 8
    assert "南" in data["boxplot"]
    assert data["reference"] == "北"
    assert data["kruskal_wallis"]["p_value"] < 0.01


def test_model_endpoints():
    metrics = model_metrics()
    assert metrics["available"] is True
    assert metrics["best_model"] == "hist_gb"
    assert len(metrics["models"]) == 6
    assert len(metrics["ablation"]) == 3

    importance = model_importance()
    assert importance["available"] is True
    assert len(importance["features"]) <= 15
    assert importance["features"][0]["importance_mean"] >= 0


def test_model_predictions_endpoint_returns_scatter_points():
    data = model_predictions()
    assert data["available"] is True
    assert data["model"] == "hist_gb"
    assert len(data["points"]) > 0
    assert set(data["points"][0]) == {"actual", "predicted"}


def test_predict_vector_matches_training_columns():
    context = load_context()
    assert len(context["columns"]) == 40
    vector = build_feature_vector(
        {"district": "天河区", "area": 90.0, "orientation": "南", "floor_level": "中", "rooms": 3},
        context,
    )
    assert isinstance(vector, np.ndarray)
    assert len(vector) == 40
    columns = context["columns"]
    assert vector[columns.index("area")] == pytest.approx(90.0)
    assert vector[columns.index("log_area")] == pytest.approx(np.log(90.0))
    assert vector[columns.index("district=天河区")] == 1.0
    assert vector[columns.index("is_south")] == 1.0
    assert vector[columns.index("floor_ratio")] == pytest.approx(0.5)


def test_predict_rejects_invalid_area():
    context = load_context()
    with pytest.raises(ValueError, match="面积必须为正数"):
        build_feature_vector({"area": -5}, context)


def test_predict_endpoint_returns_positive_price():
    result = predict(
        PredictRequest(
            district="天河区",
            area=90.0,
            orientation="南",
            floor_level="中",
            rooms=3,
            halls=2,
            total_floors=18,
        )
    )
    assert result["available"] is True
    assert result["model"] == "ridge"
    assert result["predicted_unit_price"] > 0


def test_effective_ridge_coefficients_are_aligned():
    context = load_context()
    coefficients, intercept = effective_ridge_coefficients(columns=context["columns"])
    assert len(coefficients) == len(context["columns"])
    assert np.isfinite(intercept)


def test_static_export_writes_all_files(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(export_static, "OUTPUT_DIR", tmp_path)
    outputs = export_static.export_all()
    assert set(outputs) == {
        "overview", "preprocessing", "price_comparison", "fields", "orientation",
        "metrics", "importance", "predictions", "static_model",
    }
    for name, path in outputs.items():
        assert Path(path).exists()
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        assert isinstance(payload, dict)

    # 单价对比图：静态 JSON 与本地接口必须逐点一致，避免双形态数字漂移。
    price = json.loads((tmp_path / "price_comparison.json").read_text(encoding="utf-8"))
    assert price["suspect_count"] == price_comparison()["suspect_count"]
    assert price["points"] == price_comparison()["points"]

    model = json.loads((tmp_path / "static_model.json").read_text(encoding="utf-8"))
    assert len(model["features"]) == len(model["coefficients"])
    assert len(model["features"]) == 40
    assert model["intercept"] is not None

    # 回归：参考组的 p_value 为 NaN，必须以 null 写出，否则浏览器 JSON.parse 失败。
    raw_text = (tmp_path / "orientation.json").read_text(encoding="utf-8")
    assert "NaN" not in raw_text and "Infinity" not in raw_text
    payload = json.loads(raw_text, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    assert any(item.get("p_value") is None for item in payload["premium"])


def test_fallback_route_serves_real_static_files():
    """已存在的静态文件（如纯 HTML 保底版）不能被兜底路由吞掉。"""
    page = fallback("fallback.html")
    assert Path(page.path).name == "fallback.html"
    index = fallback("index.html")
    assert Path(index.path).name == "index.html"
    unknown = fallback("not-exists.html")
    assert Path(unknown.path).name == "index.html"

def test_frontend_has_hover_annotations():
    """前端注解为纯 CSS 悬停「注」标，覆盖六个区块，且不含不当措辞。"""
    root = Path(__file__).resolve().parents[1]
    html = (root / "web" / "frontend" / "index.html").read_text(encoding="utf-8")
    js = (root / "web" / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
    css = (root / "web" / "frontend" / "assets" / "style.css").read_text(encoding="utf-8")

    assert 'class="anno"' in html
    assert html.count("anno-body") >= 30
    assert html.count("anno-section") >= 6
    assert "答辩" not in html and "小抄" not in html
    assert ".anno:hover .anno-body" in css
    assert "bindAnnotations" not in js
