#!/usr/bin/env python3
"""Check the threaded capture -> HandTracker VIDEO-mode pipeline.

Examples:
  Windows laptop webcam:
    python tools/tracking_check.py --source 0 --wait-seconds 20 --measure-seconds 5
  WSL video-file simulation:
    python tools/tracking_check.py --source /tmp/sim_hand.mp4 --loop --reconnect-delay 0

One annotated still may be saved locally as evidence.  No video or audio is
recorded.  All timing is PC-SIM only and must not be reported as Pi 3 results.
"""

from __future__ import annotations

import argparse
import collections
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
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.capture import CaptureConfig, LatestFrameCapture  # noqa: E402
from src.hand_tracker import HandTracker  # noqa: E402
from webcam_hand_check import annotate  # noqa: E402


def _stats(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"n": 0, "median_ms": None, "p95_ms": None, "max_ms": None}
    return {
        "n": len(values),
        "median_ms": round(statistics.median(values), 3),
        "p95_ms": round(float(np.percentile(values, 95)), 3),
        "max_ms": round(max(values), 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="0", help="camera index or video file path")
    parser.add_argument("--backend", default="auto")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--pixel-format", default=None, help="e.g. MJPG for Pi V4L2; leave unset on DSHOW")
    parser.add_argument("--buffer-size", type=int, default=1)
    parser.add_argument("--loop", action="store_true", help="loop a video file")
    parser.add_argument("--reconnect-delay", type=float, default=None)
    parser.add_argument("--num-hands", type=int, default=1)
    parser.add_argument("--wait-seconds", type=float, default=15.0, help="max wait for first hand")
    parser.add_argument("--measure-seconds", type=float, default=5.0, help="collect for this long after first hand")
    parser.add_argument("--model", type=Path, default=REPO_ROOT / "models/hand_landmarker.task")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()

    source: int | str
    if isinstance(args.source, str) and args.source.lstrip("+-").isdigit():
        source = int(args.source)
        is_device = True
    else:
        source = str(Path(args.source).expanduser())
        is_device = False
    config = CaptureConfig(
        source=source,
        width=args.width,
        height=args.height,
        fps=args.fps,
        backend=args.backend,
        pixel_format=args.pixel_format,
        buffer_size=args.buffer_size,
        loop=args.loop,
        reconnect_delay_s=(
            0.5 if args.reconnect_delay is None else args.reconnect_delay
        ),
    )
    if args.out is None:
        args.out = REPO_ROOT / "docs/evidence" / (
            "webcam_video_check.jpg" if is_device else "phase2_video_tracking.jpg"
        )
    if args.json is None:
        args.json = REPO_ROOT / "docs/evidence" / (
            "webcam_video_tracking.json" if is_device else "phase2_video_tracking.json"
        )

    capture = LatestFrameCapture(config)
    records: list[dict[str, object]] = []
    warmup_frames = 0
    first_detection_after: float | None = None
    measured = False
    measure_start = 0.0
    best_score = -1.0
    best_image: np.ndarray | None = None
    best_meta: dict[str, object] | None = None
    anchor_ns: int | None = None
    last_timestamp_ms = -1
    handedness_counts: collections.Counter[str] = collections.Counter()
    handedness_scores: list[float] = []
    capture.start()
    loop_start = time.monotonic()
    try:
        with HandTracker(args.model, num_hands=args.num_hands, running_mode="VIDEO") as tracker:
            while True:
                now = time.monotonic()
                if not measured and now - loop_start >= args.wait_seconds:
                    break
                if measured and now - measure_start >= args.measure_seconds:
                    break

                packet = capture.read(timeout_s=0.1)
                if packet is None:
                    if capture.stats.finished:
                        break
                    continue
                if anchor_ns is None:
                    anchor_ns = packet.captured_at_ns
                timestamp_ms = max(
                    last_timestamp_ms + 1,
                    (packet.captured_at_ns - anchor_ns) // 1_000_000,
                )
                last_timestamp_ms = timestamp_ms
                frame_bgr = packet.image
                frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                infer_start = time.perf_counter()
                detections = tracker.detect(frame_rgb, timestamp_ms=int(timestamp_ms))
                inference_ms = (time.perf_counter() - infer_start) * 1000.0
                age_ms = (time.monotonic_ns() - packet.captured_at_ns) / 1_000_000.0

                if not measured:
                    if not detections:
                        warmup_frames += 1
                        continue
                    measured = True
                    measure_start = time.monotonic()
                    first_detection_after = measure_start - loop_start
                    print(
                        f"FIRST_HAND after {first_detection_after:.3f}s; "
                        f"collecting for {args.measure_seconds:.1f}s",
                        flush=True,
                    )

                records.append(
                    {
                        "t_s": round(time.monotonic() - measure_start, 4),
                        "sequence": packet.sequence,
                        "detected": bool(detections),
                        "inference_ms": inference_ms,
                        "frame_age_before_inference_ms": age_ms,
                        }
                    )
                if detections:
                    for item in detections:
                        handedness_counts[item.handedness] += 1
                        handedness_scores.append(float(item.handedness_score))
                    best = max(detections, key=lambda item: item.handedness_score)
                    if best.handedness_score > best_score:
                        best_score = best.handedness_score
                        best_image = annotate(frame_bgr, detections)
                        best_meta = {
                            "sequence": packet.sequence,
                            "landmarks": len(best.landmarks),
                            "handedness_model_output": best.handedness,
                            "handedness_score": round(best.handedness_score, 6),
                            "t_s": records[-1]["t_s"],
                        }
                if measured:
                    elapsed = time.monotonic() - measure_start
                    # One concise progress line at start and every 20 frames.
                    if len(records) == 1 or len(records) % 20 == 0:
                        with_hand = sum(1 for r in records if r["detected"])
                        print(
                            f"  tracking t={elapsed:4.2f}s frames={len(records)} "
                            f"with_hand={with_hand}",
                            flush=True,
                        )
    finally:
        capture.stop()

    elapsed = (time.monotonic() - measure_start) if measured else 0.0
    frames_processed = len(records)
    flags = [bool(r["detected"]) for r in records]
    frames_with_hand = sum(flags)
    max_consecutive = 0
    current = 0
    for flag in flags:
        current = current + 1 if flag else 0
        max_consecutive = max(max_consecutive, current)
    inf_values = [float(r["inference_ms"]) for r in records]
    age_values = [float(r["frame_age_before_inference_ms"]) for r in records]
    success = measured and frames_with_hand >= 3 and max_consecutive >= 3
    cstats = capture.stats

    report = {
        "evidence_type": "PC-SIM-LIVE-WEBCAM-VIDEO" if is_device else "PC-SIM-VIDEO-FILE",
        "warning": "PC x86_64 functional tracking smoke test only; not a Pi 3 benchmark or Thai-sign accuracy result",
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "environment": {
            "os": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "mediapipe": mp.__version__,
            "opencv": cv2.__version__,
            "numpy": np.__version__,
        },
        "input": {
            "source_kind": "camera_device" if is_device else "video_file",
            "source": str(source) if is_device else str(source),
            "requested_backend": args.backend,
            "requested_wh": [args.width, args.height],
            "requested_fps": args.fps,
            "requested_pixel_format": args.pixel_format,
            "loop": args.loop,
            "negotiated_capture_properties": capture.negotiated,
            "model": str(args.model.relative_to(REPO_ROOT)) if args.model.is_relative_to(REPO_ROOT) else str(args.model),
        },
        "pipeline": {
            "capture_thread_latest_frame_only": True,
            "hand_tracker_running_mode": "VIDEO",
            "num_hands": args.num_hands,
            "wait_seconds_requested": args.wait_seconds,
            "measure_seconds_requested": args.measure_seconds,
            "frames_seen_before_first_hand": warmup_frames,
            "raw_video_recorded": False,
            "audio_recorded": False,
        },
        "result": {
            "tracking_smoke_passed": bool(success),
            "hand_was_detected": bool(measured),
            "first_detection_after_s": None if first_detection_after is None else round(first_detection_after, 3),
            "measurement_elapsed_s": round(elapsed, 3),
            "frames_processed": frames_processed,
            "frames_with_hand": frames_with_hand,
            "detection_ratio": round(frames_with_hand / frames_processed, 6) if frames_processed else 0.0,
            "max_consecutive_hand_frames": max_consecutive,
            "processed_fps": round(frames_processed / elapsed, 3) if elapsed > 0 else 0.0,
            "landmarks_per_detected_hand": 21 if frames_with_hand else None,
            "handedness_model_output_counts": dict(handedness_counts),
            "handedness_score_median": round(statistics.median(handedness_scores), 6) if handedness_scores else None,
            "handedness_note": "counts are per detected hand across measured frames; model output is not independently verified anatomy",
        },
        "pc_sim_timing_only": {
            "inference_ms": _stats(inf_values),
            "frame_age_before_inference_ms": _stats(age_values),
            "warning": "Measured on PC; list/dict/thread overhead and camera speed differ from Raspberry Pi 3",
        },
        "capture_stats": {
            "frames_captured": cstats.frames_captured,
            "frames_delivered": cstats.frames_delivered,
            "frames_overwritten_before_consumption": cstats.frames_overwritten,
            "read_failures": cstats.read_failures,
            "reconnect_attempts": cstats.reconnect_attempts,
            "reconnects": cstats.reconnects,
            "file_loops": cstats.loops,
            "last_error": cstats.last_error,
        },
        "saved": {
            "annotated_still": str(args.out) if best_image is not None else None,
            "best_detection": best_meta,
        },
    }
    if best_image is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(args.out), best_image):
            raise SystemExit(f"Could not write annotated still: {args.out}")
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_bytes(
        (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )

    print(
        f"RESULT passed={success} hand_was_detected={measured} frames_processed={frames_processed} "
        f"frames_with_hand={frames_with_hand} max_consecutive={max_consecutive}",
        flush=True,
    )
    print(
        f"PC-SIM only: processed_fps={report['result']['processed_fps']} "
        f"inference_median_ms={report['pc_sim_timing_only']['inference_ms']['median_ms']}",
        flush=True,
    )
    print(f"capture_stats={report['capture_stats']}")
    print(f"json={args.json}")
    if best_image is not None:
        print(f"annotated_still={args.out}")
    if not measured:
        print("HAND_NOT_SEEN: camera/file capture worked, but no hand was detected in the wait window")
    return 0 if success else 2


if __name__ == "__main__":
    raise SystemExit(main())
