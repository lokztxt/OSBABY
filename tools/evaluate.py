"""Evaluate the trained Sign2Speech classifier and generate confusion matrix."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import matplotlib
import numpy as np
from sklearn.base import clone
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut, StratifiedKFold, cross_val_predict

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.features import extract_sequence_features  # noqa: E402


def load_label_names(raw_dir: Path, classes: list[int]) -> dict[int, str]:
    """Load class_id -> gesture_name mapping from label_map.json or any *.json in raw_dir."""
    candidates = [raw_dir / "label_map.json"] + sorted(raw_dir.glob("*.json"))
    for path in candidates:
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data:
                # Invert {"hello": 0, ...} -> {0: "hello", ...}
                return {int(v): str(k) for k, v in data.items()}
    return {int(c): str(c) for c in classes}


def load_groups(raw_dir: Path) -> np.ndarray | None:
    """Load person/group IDs if available."""
    for name in ("groups.npy", "person_ids.npy"):
        path = raw_dir / name
        if path.exists():
            return np.load(path)
    return None


def plot_confusion_matrix(
    cm: np.ndarray,
    class_names: list[str],
    out_path: Path,
    title: str = "Gesture Classification Confusion Matrix",
) -> None:
    """Save a labeled confusion matrix image using matplotlib."""
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(8, 6))
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    ax.figure.colorbar(im, ax=ax)

    ax.set(
        xticks=np.arange(len(class_names)),
        yticks=np.arange(len(class_names)),
        xticklabels=class_names,
        yticklabels=class_names,
        ylabel="True Label",
        xlabel="Predicted Label",
        title=title,
    )
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")

    thresh = cm.max() / 2.0 if cm.size else 0.0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j,
                i,
                format(cm[i, j], "d"),
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "black",
            )

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def report_most_confused(cm: np.ndarray, class_names: list[str]) -> None:
    """Print off-diagonal confusion pairs sorted from highest to lowest."""
    pairs: list[tuple[int, str, str]] = []
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            if i != j and cm[i, j] > 0:
                pairs.append((int(cm[i, j]), class_names[i], class_names[j]))

    pairs.sort(key=lambda x: x[0], reverse=True)
    print("\nMost Confused Gesture Pairs (True -> Predicted):")
    if not pairs:
        print("  None (0 misclassifications)")
        return
    for count, true_name, pred_name in pairs:
        print(f"  {true_name} -> {pred_name}: {count} samples")


def main() -> None:
    raw_dir = PROJECT_ROOT / "data" / "raw"
    models_dir = PROJECT_ROOT / "models"
    reports_dir = PROJECT_ROOT / "reports"

    X_raw = np.load(raw_dir / "X_data.npy")
    y = np.load(raw_dir / "y_data.npy")

    meta = json.loads((models_dir / "gesture_clf_meta.json").read_text(encoding="utf-8"))
    model = joblib.load(models_dir / "gesture_clf.pkl")

    X = np.stack(
        [
            extract_sequence_features(
                seq,
                mode=meta.get("feature_mode", "mean"),
                use_z=bool(meta.get("use_z", False)),
                add_distances=bool(meta.get("add_distances", False)),
            )
            for seq in X_raw
        ],
        axis=0,
    )

    groups = load_groups(raw_dir)
    if groups is not None:
        cv = LeaveOneGroupOut()
        cv_kwargs = {"groups": groups}
        print(f"Evaluating with LeaveOneGroupOut ({len(np.unique(groups))} groups)...")
    else:
        print(
            "[WARNING] No groups.npy/person_ids.npy found. "
            "Using StratifiedKFold(n_splits=4, shuffle=True, random_state=42)."
        )
        cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=42)
        cv_kwargs = {}

    # Clone the trained estimator so cross_val_predict fits fresh per fold
    y_pred = cross_val_predict(clone(model), X, y, cv=cv, **cv_kwargs)

    classes = sorted(int(c) for c in np.unique(y))
    id_to_name = load_label_names(raw_dir, classes)
    class_names = [id_to_name.get(c, str(c)) for c in classes]

    print(f"\nClassification Report ({meta.get('best_model_name', 'Model')}):")
    print(classification_report(y, y_pred, labels=classes, target_names=class_names, digits=4, zero_division=0))

    cm = confusion_matrix(y, y_pred, labels=classes)
    out_img = reports_dir / "confusion_matrix.png"
    plot_confusion_matrix(
        cm,
        class_names,
        out_img,
        title=f"Confusion Matrix ({meta.get('best_model_name', 'Model')})",
    )
    print(f"Saved confusion matrix to {out_img}")

    report_most_confused(cm, class_names)


if __name__ == "__main__":
    main()
