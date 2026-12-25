"""Threaded USB webcam capture using OpenCV V4L2 backend.

Keeps only the most recent frame to minimize latency on Raspberry Pi 3.
"""

from __future__ import annotations

import threading
import time
from typing import Optional, Tuple

import cv2
import numpy as np


class CameraCapture:
    """Background-thread camera reader that discards stale frames."""

    def __init__(
        self,
        device_index: int = 0,
        width: int = 640,
        height: int = 480,
        fourcc: str = "MJPG",
        buffer_size: int = 1,
    ) -> None:
        self.device_index = device_index
        self.width = width
        self.height = height
        self.fourcc = fourcc
        self.buffer_size = buffer_size

        self._cap: Optional[cv2.VideoCapture] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._running = False
        self._latest_frame: Optional[np.ndarray] = None
        self._latest_ts: float = 0.0
        self._frame_count: int = 0
        self._read_failures: int = 0

    def start(self) -> "CameraCapture":
        if self._running:
            return self

        cap = cv2.VideoCapture(self.device_index, cv2.CAP_V4L2)
        if not cap.isOpened():
            cap.release()
            raise RuntimeError(f"Cannot open camera device /dev/video{self.device_index}")

        if self.fourcc:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*self.fourcc))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, self.buffer_size)

        self._cap = cap
        self._running = True
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()
        return self

    def _reader_loop(self) -> None:
        while self._running and self._cap is not None:
            ok, frame = self._cap.read()
            if not ok:
                self._read_failures += 1
                time.sleep(0.01)
                continue
            now = time.monotonic()
            with self._lock:
                self._latest_frame = frame
                self._latest_ts = now
                self._frame_count += 1

    def read(self) -> Tuple[Optional[np.ndarray], float]:
        """Return (latest_bgr_frame, monotonic_timestamp)."""
        with self._lock:
            if self._latest_frame is None:
                return None, 0.0
            return self._latest_frame.copy(), self._latest_ts

    @property
    def frame_count(self) -> int:
        with self._lock:
            return self._frame_count

    @property
    def read_failures(self) -> int:
        return self._read_failures

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None
