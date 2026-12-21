#!/usr/bin/env python3
"""Live-camera smoke test on the PC that owns the webcam.

The WSL lab cannot open /dev/video0 on this laptop, so this helper is intended
to run with Windows Python.  It captures frames into memory, runs the same
MediaPipe Hand Landmarker wrapper as the Linux code, and optionally writes one
annotated still as PC-SIM evidence.  It does not record video or audio.
"""

from __future__ import annotations

import argparse
import json
import os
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


def open_camera(index: int, backend_name: str) -> tuple[cv2.VideoCapture, str]:
    if backend_name != "auto":
        backend = {
            "dshow": cv2.CAP_DSHOW,
            "msmf": cv2.CAP_MSMF,
            "v4l2": cv2.CAP_V4L2,
            "any": cv2.CAP_ANY,
        }[backend_name]
        candidates = [(backend, backend_name)]
    elif os.name == "nt":
        candidates = [(cv2.CAP_DSHOW, "dshow"), (cv2.CAP_MSMF, "msmf")]
    else:
        candidates = [(cv2.CAP_V4L2, "v4l2"), (cv2.CAP_ANY, "any")]

    for backend, name in candidates:
        capture = cv2.VideoCapture(index, backend)
        if capture.isOpened():
            return capture, name
        capture.release()
    raise RuntimeError(f"Could not open camera index {index} (tried {candidates})")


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
                canvas, points[connection.start], points[connection.end],
                color, 3, cv2.LINE_AA,
            )
        for point in points:
            cv2.circle(canvas, point, 5, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(canvas, point, 5, color, 2, cv2.LINE_AA)
        label = f"hand {hand_index}: {detection.handedness} ({detection.handedness_score:.2f})"
        x, y = points[0]
        x, y = max(8, x - 60), max(25, y - 14)
        cv2.putText(canvas, label, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(canvas, label, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    color, 1, cv2.LINE_AA)
    return canvas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--backend", choices=["auto", "dshow", "msmf", "v4l2", "any"], default="auto")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--seconds", type=float, default=12.0, help="how long to watch for a hand")
    parser.add_argument("--min-consecutive", type=int, default=3)
    parser.add_argument("--num-hands", type=int, default=1)
    parser.add_argument("--model", type=Path, default=REPO_ROOT / "models/hand_landmarker.task")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "docs/evidence/webcam_hand_check.jpg")
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()
    if args.json is None:
        args.json = args.out.with_suffix(".json")
    if not args.model.is_file():
        raise SystemExit(f"Model not found: {args.model}")

    capture, backend_name = open_camera(args.camera, args.backend)
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    actual_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(
        f"CAMERA_OPEN backend={backend_name} requested={args.width}x{args.height} "
        f"reported={actual_width}x{actual_height}",
        flush=True,
    )
    print(f"Watching for up to {args.seconds:.1f}s; hold one hand clearly in view...", flush=True)

    started = time.perf_counter()
    frames = 0
    frames_with_hand = 0
    read_failures = 0
    consecutive = 0
    first_hand_seconds: float | None = None
    confirmed_seconds: float | None = None
    latencies_ms: list[float] = []
    best_score = -1.0
    best_image: np.ndarray | None = None
    best_detection: HandDetection | None = None
    last_status_second = -1

    try:
        with HandTracker(args.model, num_hands=args.num_hands, running_mode="IMAGE") as tracker:
            while time.perf_counter() - started < args.seconds:
                ok, frame = capture.read()
                if not ok or frame is None or frame.size == 0:
                    read_failures += 1
                    time.sleep(0.02)
                    continue
                frames += 1
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                tick = time.perf_counter()
                detections = tracker.detect(rgb)
                latencies_ms.append((time.perf_counter() - tick) * 1000.0)
                elapsed = time.perf_counter() - started

                if detections:
                    frames_with_hand += 1
                    consecutive += 1
                    if first_hand_seconds is None:
                        first_hand_seconds = elapsed
                    best = max(detections, key=lambda item: item.handedness_score)
                    if best.handedness_score > best_score:
                        best_score = best.handedness_score
                        best_image = annotate(frame, detections)
                        best_detection = best
                    if consecutive >= args.min_consecutive and confirmed_seconds is None:
                        confirmed_seconds = elapsed
                        print(
                            f"HAND_CONFIRMED at {elapsed:.2f}s: "
                            f"{len(best_detection.landmarks)} landmarks, "
                            f"handedness_model_output={best_detection.handedness} "
                            f"score={best_detection.handedness_score:.3f}",
                            flush=True,
                        )
                        break
                else:
                    consecutive = 0

                whole_second = int(elapsed)
                if whole_second != last_status_second:
                    last_status_second = whole_second
                    print(
                        f"  t={elapsed:4.1f}s frames={frames} with_hand={frames_with_hand}",
                        flush=True,
                    )
    finally:
        capture.release()

    total_seconds = time.perf_counter() - started
    confirmed = confirmed_seconds is not None
    report = {
        "evidence_type": "PC-SIM-LIVE-WEBCAM",
        "warning": "Laptop x86_64 webcam smoke test only; not a Pi 3 benchmark or Thai-sign accuracy result",
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "environment": {
            "os": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "mediapipe": mp.__version__,
            "opencv": cv2.__version__,
            "numpy": np.__version__,
        },
        "camera": {
            "index": args.camera,
            "backend": backend_name,
            "requested_wh": [args.width, args.height],
            "reported_wh": [actual_width, actual_height],
            "note": "Logical device reported by OpenCV; physical camera is the laptop webcam",
        },
        "attempt": {
            "watch_seconds": args.seconds,
            "min_consecutive": args.min_consecutive,
            "num_hands": args.num_hands,
            "observed_seconds": round(total_seconds, 3),
            "frames_read": frames,
            "read_failures": read_failures,
            "frames_with_hand": frames_with_hand,
        },
        "result": {
            "hand_confirmed": confirmed,
            "first_hand_seconds": None if first_hand_seconds is None else round(first_hand_seconds, 3),
            "confirmed_seconds": None if confirmed_seconds is None else round(confirmed_seconds, 3),
            "landmark_count": None if best_detection is None else len(best_detection.landmarks),
            "handedness_model_output": None if best_detection is None else best_detection.handedness,
            "handedness_score": None if best_detection is None else round(best_detection.handedness_score, 6),
            "note": "handedness is the model's reported label, not an independently verified anatomical label",
        },
        "pc_sim_timing_only": {
            "inference_calls": len(latencies_ms),
            "inference_ms_median": round(statistics.median(latencies_ms), 3) if latencies_ms else None,
            "inference_ms_p95": round(float(np.percentile(latencies_ms, 95)), 3) if latencies_ms else None,
            "warning": "Windows laptop with webcam; not comparable to Raspberry Pi 3 FPS or latency",
        },
        "saved": {"annotated_still": None, "raw_video_recorded": False, "audio_recorded": False},
    }

    if best_image is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(args.out), best_image):
            raise SystemExit(f"Could not write: {args.out}")
        report["saved"]["annotated_still"] = str(args.out)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    # Write LF explicitly so evidence is clean in Git even when run on Windows.
    args.json.write_bytes(
        (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )

    print(
        f"RESULT hand_confirmed={confirmed} frames_read={frames} "
        f"frames_with_hand={frames_with_hand} read_failures={read_failures}",
        flush=True,
    )
    if confirmed:
        print(f"annotated_still={args.out}")
        print(f"json={args.json}")
        return 0
    print("HAND_NOT_SEEN: camera works, but no stable hand detection inside the watch window")
    print(f"json={args.json}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
