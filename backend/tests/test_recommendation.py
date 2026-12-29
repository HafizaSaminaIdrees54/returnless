from types import SimpleNamespace

import pytest

from app.recommendation import (
    candidate_features, estimate_body_ranges, row_measurement,
    score_recommendation, to_cm,
)


def row(label, chest=None, waist=None, hip=None, length=None, inseam=None, measurements=None):
    return SimpleNamespace(label=label, chest=chest, waist=waist, hip=hip,
                           length=length, inseam=inseam, measurements=measurements or {})


def product(rows, unit="cm", cut="Regular", stretch=False):
    return SimpleNamespace(size_rows=rows, size_unit=unit, cut=cut, stretch=stretch)


@pytest.mark.parametrize("value,unit,expected", [(None,"cm",None),(10,"in",25.4),(100,"cm",100)])
def test_units(value, unit, expected):
    assert to_cm(value, unit) == expected


def test_body_ranges_from_chart_and_manual():
    mapping = SimpleNamespace(chest_min=36, chest_max=40, waist_min=None, waist_max=None,
                              hip_min=38, hip_max=42, measurement_unit="in")
    ranges = estimate_body_ranges(mapping)
    assert ranges["chest"]["target"] == pytest.approx(38 * 2.54)
    assert ranges["hip"]["min"] == pytest.approx(38 * 2.54)
    assert estimate_body_ranges(body_measurements={"bust": 36, "ignored": 5}, body_unit="in")["chest"]["target"] == pytest.approx(91.44)


def test_missing_measurements_rejected():
    with pytest.raises(ValueError):
        estimate_body_ranges(body_measurements={"height": 170})
    with pytest.raises(ValueError):
        estimate_body_ranges(SimpleNamespace(chest_min=None,chest_max=None,waist_min=None,waist_max=None,hip_min=None,hip_max=None,measurement_unit="cm"))
    with pytest.raises(ValueError):
        score_recommendation(product([]), 170, "Regular", body_measurements={"chest": 96})
    with pytest.raises(ValueError):
        score_recommendation(product([row("M", length=70)]), 170, "Regular", body_measurements={"chest": 96})


@pytest.mark.parametrize("preference,expected", [("Slim","M"),("Regular","M"),("Relaxed","L")])
def test_rank_actual_sizes(preference, expected):
    p = product([row("L",112),row("S",96),row("M",104)])
    result = score_recommendation(p, 175, preference, body_measurements={"chest": 98})
    assert result["recommended_size"] == expected
    assert result["engine_version"] == "rule-based-v2"
    assert 30 <= result["confidence"] <= 96
    assert len(result["candidate_features"]) == 3
    assert len(result["candidate_features"][0]["features"]) == 11


def test_cut_stretch_and_units():
    rows = [row("S",38),row("M",42)]
    bounds = estimate_body_ranges(body_measurements={"chest": 96})
    regular = candidate_features(product(rows,"in"), rows, bounds, 170, "Slim")
    stretch = candidate_features(product(rows,"in","Slim",True), rows, bounds, 170, "Slim")
    assert regular[0]["dimensions"][0]["garment_cm"] == pytest.approx(96.52)
    assert regular[0]["rule_score"] != stretch[0]["rule_score"]


def test_length_and_missing_dimensions():
    rows = [row("S",100,length=65,inseam=70), row("M",108,length=72,inseam=80)]
    result = score_recommendation(product(rows), 195, "Regular", body_measurements={"chest":100,"waist":80})
    assert result["matched_dimensions"][0]["measurement"] == "chest"
    assert result["candidate_features"][0]["features"][-1] == 1
    assert row_measurement(row("M",measurements={"bust":100}),"chest") == 100
    assert row_measurement(row("M",measurements={"sleeve_length":60}),"sleeve_length") == 60


def test_incomplete_rows_never_win():
    result = score_recommendation(product([row("S"),row("M",104)]), 170, "Regular", body_measurements={"chest":98})
    assert result["recommended_size"] == "M"
    assert len(result["candidate_features"]) == 1


def test_model_and_fallback():
    class Probabilities(list):
        pass
    class Model:
        classes_ = [0, 1]
        def predict_proba(self, features):
            return Probabilities([[0.9,0.1],[0.1,0.9]])
    p = product([row("S",100),row("M",108)])
    result = score_recommendation(p,170,"Regular",body_measurements={"chest":96},model=Model(),model_version="test")
    assert result["recommended_size"] == "M"
    assert result["engine_version"] == "test"
    fallback = score_recommendation(p,170,"Regular",body_measurements={"chest":96},model=object())
    assert fallback["recommended_size"] == "S"
    assert fallback["engine_version"] == "rule-based-v2"
