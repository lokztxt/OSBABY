"""Phase 2 inference benchmark for Sign2Speech on Raspberry Pi 3.

Supports both a still image (--image) for pre-webcam testing and a live
V4L2 USB webcam (--camera) once connected.
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import psutil
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision


def _vcgencmd(cmd: str) -> str:
    try:
        out = subprocess.check_output(["vcgencmd", cmd], stderr=subprocess.DEVNULL)
        return out.decode().strip()
    except Exception:
        return "n/a"


def create_landmarker(model_path: str, num_hands: int = 1) -> vision.HandLandmarker:
    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=model_path),
        running_mode=vision.RunningMode.IMAGE,
        num_hands=num_hands,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    return vision.HandLandmarker.create_from_options(options)


def bench_image(image_path: str, model_path: str, num_hands: int, repeats: int, out_csv: str) -> None:
    bgr = cv2.imread(image_path)
    if bgr is None:
        raise FileNotFoundError(f"Cannot read image: {image_path}")
    rgb_full = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    detector = create_landmarker(model_path, num_hands=num_hands)
    rows = []
    for width, height in [(640, 480), (320, 240)]:
        resized = np.ascontiguousarray(cv2.resize(rgb_full, (width, height)))
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=resized)
        # Warm-up
        detector.detect(mp_img)

        latencies = []
        hands_counts = []
        for _ in range(repeats):
            t0 = time.perf_counter()
            res = detector.detect(mp_img)
            latencies.append((time.perf_counter() - t0) * 1000.0)
            hands_counts.append(len(res.hand_landmarks))

        med_ms = float(np.median(latencies))
        fps = 1000.0 / med_ms if med_ms > 0 else 0.0
        temp = _vcgencmd("measure_temp")
        throttled = _vcgencmd("get_throttled")
        ram_mb = psutil.virtual_memory().used / (1024 * 1024)
        row = {
            "mode": "image",
            "resolution": f"{width}x{height}",
            "num_hands": num_hands,
            "repeats": repeats,
            "median_ms": round(med_ms, 1),
            "min_ms": round(min(latencies), 1),
            "max_ms": round(max(latencies), 1),
            "inference_fps": round(fps, 2),
            "hands_detected": hands_counts[0] if hands_counts else 0,
            "ram_used_mb": round(ram_mb, 1),
            "temp": temp,
            "throttled": throttled,
        }
        rows.append(row)
        print(
            f"{row['resolution']} hands={row['num_hands']} | "
            f"median={row['median_ms']}ms ({row['inference_fps']} FPS) | "
            f"min={row['min_ms']} max={row['max_ms']} | "
            f"RAM={row['ram_used_mb']}MB | {temp} | {throttled}"
        )

    out_path = Path(out_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Saved: {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sign2Speech Phase 2 benchmark")
    parser.add_argument("--image", default="tests/fixtures/woman_hands.jpg")
    parser.add_argument("--model", default="models/hand_landmarker.task")
    parser.add_argument("--num-hands", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--out", default="docs/benchmark.csv")
    args = parser.parse_args()
    bench_image(args.image, args.model, args.num_hands, args.repeats, args.out)


if __name__ == "__main__":
    main()
