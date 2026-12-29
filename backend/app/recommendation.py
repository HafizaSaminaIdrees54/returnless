from math import exp

SIZE_ORDER = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL", "4XL", "5XL"]
FIT_EASE_CM = {"Slim": 2.0, "Regular": 6.0, "Relaxed": 12.0}
CUT_CODE = {"Slim": -1.0, "Regular": 0.0, "Relaxed": 1.0}


def to_cm(value, unit):
    if value is None:
        return None
    return float(value) * (2.54 if unit == "in" else 1.0)


def estimate_body_ranges(mapping=None, body_measurements=None, body_unit="cm"):
    """Ranges are body-size ranges from the selected brand chart, not garment dimensions."""
    if mapping is not None:
        ranges = {}
        for key in ("chest", "waist", "hip"):
            low = to_cm(getattr(mapping, f"{key}_min"), mapping.measurement_unit)
            high = to_cm(getattr(mapping, f"{key}_max"), mapping.measurement_unit)
            if low is not None and high is not None:
                ranges[key] = {"min": low, "max": high, "target": (low + high) / 2}
        if not ranges:
            raise ValueError("The selected brand chart has no chest, waist, or hip ranges to compare")
        return ranges
    ranges = {}
    for key, value in (body_measurements or {}).items():
        key = "chest" if key == "bust" else key
        if key not in {"chest", "waist", "hip"}:
            continue
        cm = to_cm(value, body_unit)
        ranges[key] = {"min": cm, "max": cm, "target": cm}
    if not ranges:
        raise ValueError("No usable body measurements or verified brand chart were provided")
    return ranges


def row_measurement(row, key):
    if key == "chest":
        return row.chest if row.chest is not None else (row.measurements or {}).get("bust")
    value = getattr(row, key, None)
    if value is not None:
        return value
    return (row.measurements or {}).get(key)


def candidate_features(product, rows, body_ranges, height_cm, preference):
    ordered = sorted(rows, key=lambda row: (SIZE_ORDER.index(row.label.upper()) if row.label.upper() in SIZE_ORDER else 999, row.label))
    available = []
    for row in ordered:
        garment_unit = getattr(product, "size_unit", "cm") or "cm"
        errors = []
        dimensions = []
        for body_key in ("chest", "waist", "hip"):
            bounds = body_ranges.get(body_key)
            if not bounds:
                continue
            product_key = body_key
            raw = row_measurement(row, product_key)
            if raw is None:
                continue
            garment = to_cm(raw, garment_unit)
            ease = garment - bounds["target"]
            preference_ease = FIT_EASE_CM.get(preference, FIT_EASE_CM["Regular"])
            cut = getattr(product, "cut", "Regular") or "Regular"
            # A slim cut needs slightly more garment room to feel like the same preference;
            # a relaxed cut needs slightly less. Stretch makes a close ease less restrictive.
            target_ease = preference_ease + (-CUT_CODE.get(cut, 0.0) * 1.5)
            if getattr(product, "stretch", False) and preference == "Slim":
                target_ease -= 1.5
            tolerance = 6.0 + (3.0 if getattr(product, "stretch", False) else 0.0)
            error = abs(ease - target_ease)
            if ease < 0 and not getattr(product, "stretch", False):
                error += abs(ease) * 1.35
            errors.append(error / tolerance)
            dimensions.append({"measurement": body_key, "garment_cm": round(garment, 2), "body_range_cm": [round(bounds["min"], 2), round(bounds["max"], 2)], "ease_cm": round(ease, 2)})

        # Height only affects ranking when the merchant has entered garment length data.
        length_key = "inseam" if row_measurement(row, "inseam") is not None else "length"
        raw_length = row_measurement(row, length_key)
        length_error = 0.0
        length_available = 0.0
        if raw_length is not None:
            length_values = [to_cm(row_measurement(r, length_key), garment_unit) for r in ordered if row_measurement(r, length_key) is not None]
            if len(length_values) > 1 and max(length_values) > min(length_values):
                height_percentile = max(0.0, min(1.0, (height_cm - 145.0) / 55.0))
                chart_percentile = (to_cm(raw_length, garment_unit) - min(length_values)) / (max(length_values) - min(length_values))
                length_error = abs(chart_percentile - height_percentile)
                length_available = 1.0
        mean_error = sum(errors) / len(errors) if errors else 1.5
        rule_score = 100.0 * exp(-mean_error * 0.7 - length_error * 0.4)
        # Fixed-width feature vector for the optional scikit-learn ranker.
        def error_for(key):
            bounds = body_ranges.get(key)
            raw = row_measurement(row, key)
            if not bounds or raw is None:
                return 2.0
            ease = to_cm(raw, garment_unit) - bounds["target"]
            target = FIT_EASE_CM.get(preference, 6.0) + (-CUT_CODE.get(getattr(product, "cut", "Regular"), 0.0) * 1.5)
            if product.stretch and preference == "Slim":
                target -= 1.5
            return min(4.0, abs(ease - target) / (6.0 + (3.0 if product.stretch else 0.0)))
        index = ordered.index(row)
        body_uncertainty = sum(bounds["max"] - bounds["min"] for bounds in body_ranges.values()) / max(1, len(body_ranges))
        vector = [
            float(height_cm),
            {"Slim": -1.0, "Regular": 0.0, "Relaxed": 1.0}.get(preference, 0.0),
            CUT_CODE.get(getattr(product, "cut", "Regular"), 0.0),
            float(bool(getattr(product, "stretch", False))),
            index / max(1, len(ordered) - 1),
            min(1.0, body_uncertainty / 30.0),
            error_for("chest"), error_for("waist"), error_for("hip"),
            length_error, length_available,
        ]
        available.append({"row": row, "features": vector, "rule_score": rule_score, "dimensions": dimensions, "fit_error": mean_error + length_error * 0.5})
    return available


def score_recommendation(product, height_cm, preference, reference_size=None, *, brand_mapping=None, body_measurements=None, body_unit="cm", model=None, model_version="rule-based-v2"):
    """Rank actual merchant chart rows using body ranges, garment ease, cut, stretch, and height."""
    rows = list(getattr(product, "size_rows", []) or [])
    if not rows:
        raise ValueError("No size chart is configured for this product")
    body_ranges = estimate_body_ranges(brand_mapping, body_measurements, body_unit)
    candidates = candidate_features(product, rows, body_ranges, height_cm, preference)
    candidates = [candidate for candidate in candidates if candidate["dimensions"]]
    if not candidates:
        raise ValueError("The product size chart has no garment measurements that match the available body data")

    if model is not None:
        try:
            probabilities = model.predict_proba([candidate["features"] for candidate in candidates])
            positive_index = list(model.classes_).index(1)
            ranked_scores = [float(row[positive_index]) * 100 for row in probabilities]
            engine_version = model_version
        except (ValueError, AttributeError, IndexError):
            ranked_scores = [candidate["rule_score"] for candidate in candidates]
            engine_version = "rule-based-v2"
    else:
        ranked_scores = [candidate["rule_score"] for candidate in candidates]
        engine_version = "rule-based-v2"

    ranked = sorted(zip(candidates, ranked_scores), key=lambda item: (item[1], -item[0]["fit_error"]), reverse=True)
    best, best_score = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None
    coverage = len(best["dimensions"]) / max(1, len(body_ranges))
    margin = max(0.0, best_score - (second[1] if second else 0.0))
    # This is a transparent heuristic confidence, not a calibrated probability.
    confidence = round(max(30.0, min(96.0, 48.0 + best_score * 0.30 + coverage * 12.0 + min(margin, 30.0) * 0.25)))
    alternative = second[0]["row"].label if confidence < 70 and second else None
    matched = ", ".join(d["measurement"] for d in best["dimensions"]) or "available garment measurements"
    source_name = getattr(brand_mapping, "brand", None) or "your measurements"
    fit_note = f"{best['row'].label} best matches your {preference.lower()} fit preference using {matched} from {source_name} and this product's garment chart."
    return {
        "recommended_size": best["row"].label,
        "confidence": confidence,
        "alternative_size": alternative,
        "fit_note": fit_note,
        "explanation": fit_note,
        "model": engine_version,
        "engine_version": engine_version,
        "body_ranges": body_ranges,
        "candidate_features": [{"size": item["row"].label, "features": item["features"], "rule_score": round(item["rule_score"], 4)} for item in candidates],
        "matched_dimensions": best["dimensions"],
    }
