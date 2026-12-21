#!/usr/bin/env python3
"""Phase 2 PC-SIM smoke test: official image -> 21 hand landmarks.

This proves that the wrapper, model file and Python environment work on this
computer.  It is NOT a gesture-recognition test and NOT a Raspberry Pi 3
performance measurement.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.hand_tracker import HandDetection, HandTracker  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def annotate(image_bgr: np.ndarray, detections: list[HandDetection]) -> np.ndarray:
    canvas = image_bgr.copy()
    height, width = canvas.shape[:2]
    colors = [(20, 180, 255), (255, 140, 20), (80, 220, 80), (220, 80, 220)]
    for hand_index, detection in enumerate(detections):
        color = colors[hand_index % len(colors)]
        points = [
            (int(round(point.x * width)), int(round(point.y * height)))
            for point in detection.landmarks
        ]
        for connection in mp.tasks.vision.HandLandmarksConnections.HAND_CONNECTIONS:
            cv2.line(
                canvas,
                points[connection.start],
                points[connection.end],
                color,
                3,
                cv2.LINE_AA,
            )
        for point in points:
            cv2.circle(canvas, point, 5, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(canvas, point, 5, color, 2, cv2.LINE_AA)
        label = f"hand {hand_index}: {detection.handedness} ({detection.handedness_score:.2f})"
        x, y = points[0]
        y = max(25, y - 14)
        cv2.putText(
            canvas,
            label,
            (max(8, x - 60), y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 0),
            3,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            label,
            (max(8, x - 60), y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            color,
            1,
            cv2.LINE_AA,
        )
    return canvas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, default=REPO_ROOT / "tests/fixtures/woman_hands.jpg")
    parser.add_argument("--model", type=Path, default=REPO_ROOT / "models/hand_landmarker.task")
    parser.add_argument("--num-hands", type=int, default=2, help="2 is for this two-hand smoke image only")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "docs/evidence/phase2_smoke_hands.jpg")
    parser.add_argument("--json", type=Path, default=REPO_ROOT / "docs/evidence/phase2_smoke_landmarks.json")
    args = parser.parse_args()

    image_bgr = cv2.imread(str(args.image), cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise SystemExit(f"Could not read image: {args.image}")
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)

    started = time.perf_counter()
    with HandTracker(args.model, num_hands=args.num_hands, running_mode="IMAGE") as tracker:
        load_ms = (time.perf_counter() - started) * 1000.0
        detections = tracker.detect(image_rgb)
        # Warm-up + five repeated still-image calls: timing is PC-SIM only.
        tracker.detect(image_rgb)
        timings_ms = []
        for _ in range(5):
            tick = time.perf_counter()
            tracker.detect(image_rgb)
            timings_ms.append((time.perf_counter() - tick) * 1000.0)

    annotated = annotate(image_bgr, detections)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(args.out), annotated):
        raise SystemExit(f"Could not write annotated image: {args.out}")

    hands = []
    for index, detection in enumerate(detections):
        xs = [point.x for point in detection.landmarks]
        ys = [point.y for point in detection.landmarks]
        hands.append(
            {
                "index": index,
                "landmark_count": len(detection.landmarks),
                "handedness_model_output": detection.handedness,
                "handedness_score": round(detection.handedness_score, 6),
                "normalized_bbox_xyxy": [
                    round(min(xs), 6),
                    round(min(ys), 6),
                    round(max(xs), 6),
                    round(max(ys), 6),
                ],
                "landmarks_xyz": [
                    [round(p.x, 6), round(p.y, 6), round(p.z, 6)]
                    for p in detection.landmarks
                ],
            }
        )

    report = {
        "evidence_type": "PC-SIM",
        "warning": "x86_64 WSL smoke test only; not a Pi 3 benchmark and not a gesture accuracy result",
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "mediapipe": mp.__version__,
            "opencv": cv2.__version__,
            "numpy": np.__version__,
        },
        "inputs": {
            "image": str(args.image.relative_to(REPO_ROOT)),
            "image_sha256": sha256(args.image),
            "image_dimensions_wh": [int(image_bgr.shape[1]), int(image_bgr.shape[0])],
            "model": str(args.model.relative_to(REPO_ROOT)),
            "model_sha256": sha256(args.model),
            "running_mode": "IMAGE",
            "num_hands_requested": args.num_hands,
        },
        "result": {
            "hands_detected": len(detections),
            "hands": hands,
        },
        "pc_sim_timing_only": {
            "model_init_ms": round(load_ms, 3),
            "repeat_still_inference_ms": [round(value, 3) for value in timings_ms],
            "repeat_still_median_ms": round(statistics.median(timings_ms), 3),
            "warning": "Repeated identical still images in WSL; not FPS or latency on Raspberry Pi 3",
        },
        "outputs": {"annotated_image": str(args.out.relative_to(REPO_ROOT))},
    }
    args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"PC-SIM smoke test on {platform.machine()} / MediaPipe {mp.__version__}")
    print(f"hands_detected={len(detections)} (requested num_hands={args.num_hands})")
    for hand in hands:
        print(
            f"  hand {hand['index']}: landmarks={hand['landmark_count']} "
            f"handedness_model_output={hand['handedness_model_output']} "
            f"score={hand['handedness_score']:.3f} "
            f"bbox={hand['normalized_bbox_xyxy']}"
        )
    print(f"timing PC-SIM only: init={load_ms:.1f} ms, repeated still median={statistics.median(timings_ms):.1f} ms")
    print(f"annotated={args.out}")
    print(f"json={args.json}")
    return 0 if detections and all(len(h.landmarks) == 21 for h in detections) else 1


if __name__ == "__main__":
    raise SystemExit(main())
