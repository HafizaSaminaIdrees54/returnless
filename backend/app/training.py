import io
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from .models import RecommendationFeedback, RecommendationModel, RecommendationEvent
from .recommendation import SIZE_ORDER

MIN_VERIFIED_EVENTS = 30


def load_active_model(db: Session):
    record = db.query(RecommendationModel).filter_by(is_active=True).order_by(RecommendationModel.activated_at.desc()).first()
    if not record:
        return None, "rule-based-v2"
    try:
        import joblib
        if record.artifact_data:
            return joblib.load(io.BytesIO(record.artifact_data)), record.version
        if record.artifact_path and Path(record.artifact_path).is_file():
            return joblib.load(record.artifact_path), record.version
        return None, "rule-based-v2"
    except (ImportError, OSError, ValueError, EOFError):
        return None, "rule-based-v2"


def active_version(db: Session):
    return db.query(RecommendationModel).filter_by(is_active=True).order_by(RecommendationModel.activated_at.desc()).first()


def model_status(db: Session):
    verified = db.query(RecommendationFeedback.recommendation_event_id).filter_by(verified=True).distinct().count()
    active = active_version(db)
    latest = db.query(RecommendationModel).order_by(RecommendationModel.created_at.desc()).first()
    due_at = latest.created_at + timedelta(days=7) if latest else None
    return {
        "active_version": active.version if active else "rule-based-v2",
        "active_algorithm": active.algorithm if active else "rule-based",
        "active_accuracy": active.accuracy if active else None,
        "active_sample_count": active.sample_count if active else 0,
        "verified_event_count": verified,
        "minimum_events": MIN_VERIFIED_EVENTS,
        "can_train": verified >= MIN_VERIFIED_EVENTS,
        "last_attempt_at": latest.created_at.isoformat() if latest else None,
        "next_attempt_at": due_at.isoformat() if due_at else None,
        "latest_status": latest.status if latest else "rule-based fallback",
    }


def _target_size(event: RecommendationEvent, feedback: RecommendationFeedback, sizes: list[str]):
    if event.recommended_size not in sizes:
        return None
    index = sizes.index(event.recommended_size)
    if feedback.result == "too_small":
        index += 1
    elif feedback.result == "too_large":
        index -= 1
    return sizes[index] if 0 <= index < len(sizes) else None


def _training_events(db: Session):
    feedback_rows = db.query(RecommendationFeedback).filter_by(verified=True).order_by(RecommendationFeedback.created_at.asc()).all()
    grouped = {}
    for feedback in feedback_rows:
        event = db.query(RecommendationEvent).filter_by(id=feedback.recommendation_event_id, tenant_id=feedback.tenant_id).first()
        if not event or event.id in grouped or not isinstance(event.candidate_features, list) or len(event.candidate_features) < 2:
            continue
        sizes = list(dict.fromkeys(str(item.get("size")) for item in event.candidate_features))
        target = _target_size(event, feedback, sizes)
        feature_by_size = {str(item.get("size")): item.get("features") for item in event.candidate_features}
        if target not in feature_by_size or any(not isinstance(feature_by_size.get(size), list) for size in sizes):
            continue
        grouped[event.id] = {"sizes": sizes, "target": target, "features": feature_by_size, "rule_scores": {str(item.get("size")): float(item.get("rule_score") or 0) for item in event.candidate_features}}
    return grouped


def train_and_evaluate(db: Session):
    events = _training_events(db)
    stamp = datetime.utcnow()
    if len(events) < MIN_VERIFIED_EVENTS:
        record = RecommendationModel(version=f"insufficient-{stamp:%Y%m%dT%H%M%S}", algorithm="scikit-learn-logistic-regression", status="insufficient_data", sample_count=len(events), accuracy=None, metrics={"minimum_events": MIN_VERIFIED_EVENTS})
        db.add(record); db.commit()
        return {"status": "insufficient_data", "verified_events": len(events), "minimum_events": MIN_VERIFIED_EVENTS}

    ordered_ids = sorted(events)
    holdout_count = max(1, round(len(ordered_ids) * 0.2))
    test_ids = set(ordered_ids[-holdout_count:])
    train_ids = [event_id for event_id in ordered_ids if event_id not in test_ids]
    if not train_ids or not test_ids:
        return {"status": "insufficient_data", "verified_events": len(events), "minimum_events": MIN_VERIFIED_EVENTS}

    X, y = [], []
    for event_id in train_ids:
        event = events[event_id]
        for size in event["sizes"]:
            X.append(event["features"][size])
            y.append(1 if size == event["target"] else 0)
    if len(set(y)) < 2:
        record = RecommendationModel(version=f"insufficient-{stamp:%Y%m%dT%H%M%S}", algorithm="scikit-learn-logistic-regression", status="insufficient_data", sample_count=len(events), accuracy=None, metrics={"reason": "Feedback does not yet provide both selected and rejected size examples"})
        db.add(record); db.commit()
        return {"status": "insufficient_data", "verified_events": len(events)}

    try:
        import joblib
        from sklearn.linear_model import LogisticRegression
    except ImportError:
        record = RecommendationModel(version=f"unavailable-{stamp:%Y%m%dT%H%M%S}", algorithm="scikit-learn-logistic-regression", status="dependency_missing", sample_count=len(events), accuracy=None, metrics={"required": "scikit-learn and joblib"})
        db.add(record); db.commit()
        return {"status": "dependency_missing", "required": "scikit-learn and joblib"}
    model = LogisticRegression(max_iter=1200, class_weight="balanced", random_state=42)
    model.fit(X, y)
    new_correct, baseline_correct = 0, 0
    for event_id in test_ids:
        event = events[event_id]
        matrix = [event["features"][size] for size in event["sizes"]]
        probabilities = model.predict_proba(matrix)[:, list(model.classes_).index(1)]
        predicted = event["sizes"][int(probabilities.argmax())]
        baseline = max(event["sizes"], key=lambda size: event["rule_scores"].get(size, 0))
        new_correct += int(predicted == event["target"])
        baseline_correct += int(baseline == event["target"])
    accuracy = new_correct / len(test_ids)
    baseline_accuracy = baseline_correct / len(test_ids)
    previous = active_version(db)
    previous_accuracy = previous.accuracy if previous and previous.algorithm != "rule-based" else baseline_accuracy
    if accuracy + 1e-9 < previous_accuracy:
        record = RecommendationModel(version=f"rejected-{stamp:%Y%m%dT%H%M%S}", algorithm="scikit-learn-logistic-regression", status="rejected", sample_count=len(events), accuracy=accuracy, metrics={"baseline_accuracy": baseline_accuracy, "previous_accuracy": previous_accuracy, "holdout_events": len(test_ids)})
        db.add(record); db.commit()
        return {"status": "rejected", "accuracy": accuracy, "previous_accuracy": previous_accuracy, "active_version": previous.version if previous else "rule-based-v2"}

    version = f"sklearn-v{stamp:%Y%m%dT%H%M%S}"
    artifact = io.BytesIO()
    joblib.dump(model, artifact, compress=3)
    db.query(RecommendationModel).filter_by(is_active=True).update({"is_active": False})
    record = RecommendationModel(version=version, algorithm="scikit-learn-logistic-regression", status="active", sample_count=len(events), accuracy=accuracy, artifact_data=artifact.getvalue(), metrics={"baseline_accuracy": baseline_accuracy, "holdout_events": len(test_ids), "verified_events": len(events)}, is_active=True, activated_at=stamp)
    db.add(record); db.commit()
    return {"status": "active", "version": version, "accuracy": accuracy, "baseline_accuracy": baseline_accuracy, "verified_events": len(events)}
