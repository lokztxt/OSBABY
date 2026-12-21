"""MediaPipe Hand Landmarker wrapper used by training-free simulation tests.

The wrapper deliberately hides MediaPipe result objects from the rest of the
project.  Downstream code receives plain dataclasses with 21 landmarks.
This is the same Tasks API that will be used on the Raspberry Pi; only the
weights/runtime and the surrounding capture code differ between PC and Pi.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np

import mediapipe as mp


@dataclass(frozen=True)
class HandLandmark:
    """One normalised image landmark. x/y are relative to image width/height."""

    x: float
    y: float
    z: float


@dataclass(frozen=True)
class HandDetection:
    """One detected hand returned by :class:`HandTracker`."""

    landmarks: tuple[HandLandmark, ...]
    handedness: str
    handedness_score: float
    world_landmarks: tuple[HandLandmark, ...] = ()

    def as_xyz(self) -> tuple[tuple[float, float, float], ...]:
        """Return the 21 normalised (x, y, z) tuples in landmark order."""
        return tuple((p.x, p.y, p.z) for p in self.landmarks)


class HandTracker:
    """Thin wrapper around ``mediapipe.tasks.python.vision.HandLandmarker``.

    Parameters mirror the project plan's starting values: one hand and
    confidence 0.5.  ``running_mode`` may be ``"IMAGE"`` for a still image or
    ``"VIDEO"`` for calls that supply a monotonically increasing timestamp.
    LIVE_STREAM is intentionally not wrapped yet; it returns results through
    a callback and is not needed for the first functional milestone.
    """

    def __init__(
        self,
        model_path: str | Path | None = None,
        *,
        num_hands: int = 1,
        min_hand_detection_confidence: float = 0.5,
        min_hand_presence_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        running_mode: str = "IMAGE",
    ) -> None:
        if model_path is None:
            repo_root = Path(__file__).resolve().parents[1]
            model_path = repo_root / "models" / "hand_landmarker.task"
        model_path = Path(model_path)
        if not model_path.is_file():
            raise FileNotFoundError(
                f"Hand Landmarker model not found: {model_path}. "
                "Run tools/download_models.sh first."
            )
        if num_hands < 1:
            raise ValueError("num_hands must be >= 1")

        modes = {
            "IMAGE": mp.tasks.vision.RunningMode.IMAGE,
            "VIDEO": mp.tasks.vision.RunningMode.VIDEO,
        }
        mode_key = running_mode.upper()
        if mode_key not in modes:
            raise ValueError("running_mode must be 'IMAGE' or 'VIDEO'")
        self.running_mode = mode_key

        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=modes[mode_key],
            num_hands=num_hands,
            min_hand_detection_confidence=min_hand_detection_confidence,
            min_hand_presence_confidence=min_hand_presence_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._landmarker = mp.tasks.vision.HandLandmarker.create_from_options(options)
        self._last_timestamp_ms = -1
        self._closed = False

    @staticmethod
    def _validate_rgb(rgb: np.ndarray) -> np.ndarray:
        if not isinstance(rgb, np.ndarray):
            raise TypeError("rgb must be a numpy.ndarray")
        if rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ValueError(f"rgb must have shape (H, W, 3); got {rgb.shape}")
        if rgb.dtype != np.uint8:
            raise ValueError(f"rgb must have dtype uint8; got {rgb.dtype}")
        if not rgb.flags.c_contiguous:
            rgb = np.ascontiguousarray(rgb)
        return rgb

    def detect(
        self,
        rgb: np.ndarray,
        *,
        timestamp_ms: int | None = None,
    ) -> list[HandDetection]:
        """Detect hands in an RGB uint8 image.

        For ``IMAGE`` mode timestamp_ms is ignored.  For ``VIDEO`` mode it is
        required and must increase on every call.  An empty list means no hand
        was found; callers should treat that as a reset signal for smoothing.
        """
        if self._closed:
            raise RuntimeError("HandTracker is already closed")
        rgb = self._validate_rgb(rgb)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        if self.running_mode == "IMAGE":
            result = self._landmarker.detect(image)
        else:
            if timestamp_ms is None:
                raise ValueError("timestamp_ms is required in VIDEO mode")
            if timestamp_ms <= self._last_timestamp_ms:
                raise ValueError("timestamp_ms must be strictly increasing in VIDEO mode")
            self._last_timestamp_ms = int(timestamp_ms)
            result = self._landmarker.detect_for_video(image, self._last_timestamp_ms)

        detections: list[HandDetection] = []
        for index, hand in enumerate(result.hand_landmarks):
            landmarks = tuple(
                HandLandmark(float(p.x), float(p.y), float(p.z)) for p in hand
            )
            if len(landmarks) != 21:
                raise RuntimeError(f"expected 21 landmarks, got {len(landmarks)}")

            if index < len(result.handedness) and result.handedness[index]:
                category = result.handedness[index][0]
                name = str(category.category_name or "unknown")
                score = float(category.score)
            else:
                name, score = "unknown", 0.0

            world: tuple[HandLandmark, ...] = ()
            if index < len(result.hand_world_landmarks):
                world = tuple(
                    HandLandmark(float(p.x), float(p.y), float(p.z))
                    for p in result.hand_world_landmarks[index]
                )

            detections.append(
                HandDetection(
                    landmarks=landmarks,
                    handedness=name,
                    handedness_score=score,
                    world_landmarks=world,
                )
            )
        return detections

    def detect_one(
        self, rgb: np.ndarray, *, timestamp_ms: int | None = None
    ) -> HandDetection | None:
        """Return the first detection or ``None`` when no hand is present."""
        found = self.detect(rgb, timestamp_ms=timestamp_ms)
        return found[0] if found else None

    def close(self) -> None:
        if not self._closed:
            self._landmarker.close()
            self._closed = True

    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()
