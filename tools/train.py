"""Train and compare gesture classifiers for Sign2Speech.

Uses feature extraction from `src/features.py` (single source of truth) and
evaluates lightweight scikit-learn models suitable for Raspberry Pi 3.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import LeaveOneGroupOut, StratifiedKFold, cross_val_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

# Ensure project root is on sys.path when running `python tools/train.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features import extract_sequence_features  # noqa: E402


def build_models() -> dict[str, object]:
    """Return candidate classifiers to compare."""
    return {
        "KNN": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", KNeighborsClassifier(n_neighbors=3)),
        ]),
        "RandomForest": RandomForestClassifier(n_estimators=100, random_state=42),
        "MLP": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=1000, random_state=42)),
        ]),
        "SVM": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", SVC(kernel="rbf", probability=True, random_state=42)),
        ]),
    }


def predict_with_threshold(model: object, x_1d: np.ndarray, threshold: float = 0.7) -> tuple[str | int, float]:
    """Predict class label, returning 'none' if max probability < threshold."""
    probs = model.predict_proba(x_1d.reshape(1, -1))[0]
    best_idx = int(np.argmax(probs))
    confidence = float(probs[best_idx])
    if confidence < threshold:
        return "none", confidence
    return model.classes_[best_idx].item(), confidence


def measure_predict_ms(model: object, X: np.ndarray, repeats: int = 100) -> float:
    """Measure average single-sample predict latency in milliseconds."""
    sample = X[0:1]
    # Warm-up
    model.predict(sample)
    t0 = time.perf_counter()
    for _ in range(repeats):
        model.predict(sample)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0 / repeats
    return elapsed_ms


def measure_model_size_kb(model: object) -> float:
    """Measure serialized joblib size in KB."""
    with tempfile.NamedTemporaryFile(suffix=".pkl", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        joblib.dump(model, tmp_path)
        return tmp_path.stat().st_size / 1024.0
    finally:
        tmp_path.unlink(missing_ok=True)


def load_groups(raw_dir: Path) -> np.ndarray | None:
    """Load person/group IDs if available."""
    for name in ("groups.npy", "person_ids.npy"):
        path = raw_dir / name
        if path.exists():
            return np.load(path)
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and compare Sign2Speech classifiers.")
    parser.add_argument("--mode", default="mean", choices=("mean", "last", "flatten"))
    parser.add_argument("--use-z", action="store_true", help="Include z coordinates")
    parser.add_argument("--add-distances", action="store_true", help="Include fingertip-to-wrist distances")
    parser.add_argument("--threshold", type=float, default=0.7, help="Confidence threshold")
    args = parser.parse_args()

    raw_dir = PROJECT_ROOT / "data" / "raw"
    X_raw = np.load(raw_dir / "X_data.npy")
    y = np.load(raw_dir / "y_data.npy")

    X = np.stack(
        [
            extract_sequence_features(
                seq,
                mode=args.mode,
                use_z=args.use_z,
                add_distances=args.add_distances,
            )
            for seq in X_raw
        ],
        axis=0,
    )
    print(f"Features shape: {X.shape} (mode={args.mode}, use_z={args.use_z}, add_distances={args.add_distances})")

    groups = load_groups(raw_dir)
    if groups is not None:
        cv = LeaveOneGroupOut()
        cv_kwargs = {"groups": groups}
        print(f"Using LeaveOneGroupOut with {len(np.unique(groups))} groups.")
    else:
        print(
            "[WARNING] No data/raw/groups.npy or person_ids.npy found. "
            "Falling back to StratifiedKFold(n_splits=4) temporarily. "
            "For final evaluation, split by person to prevent data leakage."
        )
        cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=42)
        cv_kwargs = {}

    models = build_models()
    results: list[dict] = []

    print("\nModel Comparison (PC timing — re-measure on Raspberry Pi 3):")
    print(f"{'Model':<14} {'CV Acc':>10} {'Std':>8} {'Predict (ms)':>14} {'Size (KB)':>12}")
    print("-" * 62)

    for name, model in models.items():
        scores = cross_val_score(model, X, y, cv=cv, scoring="accuracy", **cv_kwargs)
        model.fit(X, y)
        pred_ms = measure_predict_ms(model, X)
        size_kb = measure_model_size_kb(model)
        mean_acc = float(scores.mean())
        std_acc = float(scores.std())

        results.append({
            "name": name,
            "model": model,
            "mean_acc": mean_acc,
            "std_acc": std_acc,
            "pred_ms": pred_ms,
            "size_kb": size_kb,
        })
        print(f"{name:<14} {mean_acc:>9.2%} {std_acc:>7.2%} {pred_ms:>13.3f} {size_kb:>11.1f}")

    best = max(results, key=lambda r: r["mean_acc"])
    best_model = best["model"]

    # Example threshold check on first sample
    label, conf = predict_with_threshold(best_model, X[0], threshold=args.threshold)
    print(f"\nBest model: {best['name']} (CV Accuracy: {best['mean_acc']:.2%})")
    print(f"Sample threshold check (threshold={args.threshold}): pred={label}, conf={conf:.3f}")

    models_dir = PROJECT_ROOT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    model_path = models_dir / "gesture_clf.pkl"
    meta_path = models_dir / "gesture_clf_meta.json"

    joblib.dump(best_model, model_path)

    metadata = {
        "sklearn_version": sklearn.__version__,
        "feature_mode": args.mode,
        "use_z": args.use_z,
        "add_distances": args.add_distances,
        "num_features": int(X.shape[1]),
        "best_model_name": best["name"],
        "cv_accuracy": round(best["mean_acc"], 4),
        "confidence_threshold": args.threshold,
        "classes": [int(c) for c in np.unique(y)],
        "trained_at": dt.datetime.now().isoformat(timespec="seconds"),
    }
    meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Saved model to {model_path}")
    print(f"Saved metadata to {meta_path}")


if __name__ == "__main__":
    main()
