"""Threaded camera/file capture that keeps only the latest frame.

The capture thread is the only code that reads from OpenCV's VideoCapture.
Consumers call :meth:`LatestFrameCapture.read` from the inference loop and
receive the newest frame available.  If inference is slower than capture, old
frames are overwritten instead of queuing up and adding latency.

The same class is used in the PC simulation lab (video file or laptop webcam)
and will be used on the Raspberry Pi (USB webcam via V4L2).
"""

from __future__ import annotations

import dataclasses
import os
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

import cv2
import numpy as np

Source = int | str | Path


@dataclass(frozen=True)
class CaptureConfig:
    """Settings for one camera or video-file source.

    For the Raspberry Pi start with ``source=0, backend="v4l2",
    pixel_format="MJPG", width=640, height=480``.  For a reproducible PC
    simulation use a video path.  ``reconnect=None`` means retry/reopen
    automatically for camera indices, but stop at EOF for files.
    """

    source: Source = 0
    width: int = 640
    height: int = 480
    fps: float = 30.0
    backend: str = "auto"
    pixel_format: str | None = None
    buffer_size: int = 1
    loop: bool = False
    reconnect: bool | None = None
    reconnect_delay_s: float = 0.5

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("width and height must be positive")
        if self.fps <= 0:
            raise ValueError("fps must be positive")
        if self.buffer_size < 1:
            raise ValueError("buffer_size must be >= 1")
        if self.reconnect_delay_s < 0:
            raise ValueError("reconnect_delay_s must be >= 0")
        if self.backend.lower() not in {"auto", "v4l2", "dshow", "msmf", "ffmpeg", "any"}:
            raise ValueError(f"unknown backend {self.backend!r}")
        if isinstance(self.source, str) and not self.source.strip():
            raise ValueError("source must not be empty")
        if not isinstance(self.source, (int, str, Path)):
            raise TypeError("source must be a camera index, path string, or pathlib.Path")

    @property
    def is_device(self) -> bool:
        return isinstance(self.source, int)

    @property
    def should_reconnect(self) -> bool:
        if self.reconnect is None:
            return self.is_device
        return bool(self.reconnect)


@dataclass(frozen=True, slots=True)
class CapturedFrame:
    """Immutable metadata plus a BGR numpy image owned by this packet."""

    image: np.ndarray
    sequence: int
    captured_at_ns: int


@dataclass(frozen=True)
class CaptureStats:
    frames_captured: int = 0
    frames_delivered: int = 0
    frames_overwritten: int = 0
    read_failures: int = 0
    reconnect_attempts: int = 0
    reconnects: int = 0
    loops: int = 0
    started_at_ns: int | None = None
    finished: bool = False
    last_error: str | None = None


class _CaptureLike(Protocol):
    def isOpened(self) -> bool: ...
    def read(self) -> tuple[bool, np.ndarray | None]: ...
    def release(self) -> None: ...


CaptureFactory = Callable[[CaptureConfig], _CaptureLike | None]


def _is_linux() -> bool:
    return sys.platform.startswith("linux")


def _backend_id(config: CaptureConfig) -> int:
    name = config.backend.lower()
    if name == "auto":
        if config.is_device:
            if os.name == "nt":
                return cv2.CAP_DSHOW
            if _is_linux():
                return cv2.CAP_V4L2
            return cv2.CAP_ANY
        return cv2.CAP_FFMPEG
    mapping = {
        "v4l2": cv2.CAP_V4L2,
        "dshow": cv2.CAP_DSHOW,
        "msmf": cv2.CAP_MSMF,
        "ffmpeg": cv2.CAP_FFMPEG,
        "any": cv2.CAP_ANY,
    }
    if name not in mapping:
        raise ValueError(f"unknown backend {config.backend!r}")
    return mapping[name]


def _open_capture(config: CaptureConfig) -> _CaptureLike | None:
    """Open and configure an OpenCV capture; return None if it cannot open."""
    source: int | str = (
        str(config.source) if isinstance(config.source, Path) else config.source
    )
    capture = cv2.VideoCapture(source, _backend_id(config))
    if not capture.isOpened():
        capture.release()
        return None

    if config.is_device:
        if config.pixel_format:
            fourcc = cv2.VideoWriter_fourcc(*config.pixel_format.upper())
            capture.set(cv2.CAP_PROP_FOURCC, fourcc)
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, config.width)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, config.height)
        capture.set(cv2.CAP_PROP_FPS, config.fps)
        capture.set(cv2.CAP_PROP_BUFFERSIZE, config.buffer_size)
    return capture


class LatestFrameCapture:
    """Capture on a background thread and expose only the newest frame."""

    def __init__(
        self,
        config: CaptureConfig,
        *,
        capture_factory: CaptureFactory | None = None,
        clock_ns: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        self.config = config
        self._factory = capture_factory or _open_capture
        self._clock_ns = clock_ns
        self._condition = threading.Condition()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._active_capture: _CaptureLike | None = None
        self._latest: CapturedFrame | None = None
        self._last_delivered_sequence = -1
        self._stats = CaptureStats()
        self._negotiated: dict[str, float | int] = {}

    @property
    def negotiated(self) -> dict[str, float | int]:
        """Properties reported by OpenCV after opening (640x480 etc.)."""
        with self._condition:
            return dict(self._negotiated)

    @property
    def stats(self) -> CaptureStats:
        with self._condition:
            return self._stats

    @property
    def is_running(self) -> bool:
        thread = self._thread
        return bool(thread is not None and thread.is_alive() and not self._stats.finished)

    def start(self) -> None:
        """Start the capture thread. A capture object can be started once."""
        with self._condition:
            if self._thread is not None:
                raise RuntimeError("capture has already been started")
            self._stats = CaptureStats(started_at_ns=self._clock_ns())
            self._thread = threading.Thread(
                target=self._run,
                name="sign2speech-capture",
                daemon=True,
            )
            self._thread.start()

    def _open(self) -> _CaptureLike | None:
        try:
            capture = self._factory(self.config)
        except Exception as exc:  # a failing driver must not kill the thread
            with self._condition:
                self._stats = dataclasses.replace(self._stats, last_error=f"open: {exc}")
                self._condition.notify_all()
            return None
        if capture is None or not capture.isOpened():
            if capture is not None:
                capture.release()
            return None
        negotiated = {
            "width": int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps": float(capture.get(cv2.CAP_PROP_FPS)),
        }
        with self._condition:
            self._negotiated = negotiated
            self._active_capture = capture
        return capture

    def _run(self) -> None:
        capture: _CaptureLike | None = None
        opened_once = False
        try:
            while not self._stop_event.is_set():
                if capture is None:
                    capture = self._open()
                    if capture is None:
                        with self._condition:
                            self._stats = dataclasses.replace(
                                self._stats,
                                reconnect_attempts=self._stats.reconnect_attempts + 1,
                                last_error=self._stats.last_error or "could not open capture",
                            )
                            self._condition.notify_all()
                        if not self.config.should_reconnect:
                            break
                        if self._stop_event.wait(self.config.reconnect_delay_s):
                            break
                        continue
                    with self._condition:
                        if opened_once and self.config.is_device:
                            self._stats = dataclasses.replace(
                                self._stats,
                                reconnects=self._stats.reconnects + 1,
                            )
                        self._condition.notify_all()
                    opened_once = True

                ok, image = capture.read()
                if self._stop_event.is_set():
                    break
                if not ok or image is None or getattr(image, "size", 0) == 0:
                    error = f"read failed from source {self.config.source!r}"
                    try:
                        capture.release()
                    finally:
                        capture = None
                        with self._condition:
                            self._active_capture = None
                            self._stats = dataclasses.replace(
                                self._stats,
                                read_failures=self._stats.read_failures + 1,
                                last_error=error,
                            )
                            self._condition.notify_all()

                    if self.config.is_device:
                        if not self.config.should_reconnect:
                            break
                        if self._stop_event.wait(self.config.reconnect_delay_s):
                            break
                        continue
                    if self.config.loop:
                        with self._condition:
                            self._stats = dataclasses.replace(
                                self._stats, loops=self._stats.loops + 1
                            )
                        if self.config.reconnect_delay_s and self._stop_event.wait(
                            self.config.reconnect_delay_s
                        ):
                            break
                        continue
                    break

                with self._condition:
                    pending = (
                        self._latest is not None
                        and self._latest.sequence > self._last_delivered_sequence
                    )
                    sequence = self._stats.frames_captured + 1
                    self._latest = CapturedFrame(
                        image=image,
                        sequence=sequence,
                        captured_at_ns=self._clock_ns(),
                    )
                    self._stats = dataclasses.replace(
                        self._stats,
                        frames_captured=sequence,
                        frames_overwritten=self._stats.frames_overwritten
                        + (1 if pending else 0),
                    )
                    self._condition.notify_all()
        finally:
            if capture is not None:
                try:
                    capture.release()
                except Exception:
                    pass
            with self._condition:
                self._active_capture = None
                self._stats = dataclasses.replace(self._stats, finished=True)
                self._condition.notify_all()

    def read(self, timeout_s: float | None = None) -> CapturedFrame | None:
        """Wait for a frame newer than the last one returned.

        Returns ``None`` on timeout or when the thread has finished and no
        undelivered frame remains.  The returned image is BGR uint8.
        """
        deadline = None if timeout_s is None else time.monotonic() + timeout_s
        with self._condition:
            while True:
                latest = self._latest
                if latest is not None and latest.sequence > self._last_delivered_sequence:
                    self._last_delivered_sequence = latest.sequence
                    self._stats = dataclasses.replace(
                        self._stats,
                        frames_delivered=self._stats.frames_delivered + 1,
                    )
                    return latest
                if self._stats.finished:
                    return None
                if deadline is None:
                    self._condition.wait()
                else:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return None
                    self._condition.wait(remaining)

    def stop(self, timeout_s: float = 2.0) -> None:
        """Stop the capture thread and release the device."""
        self._stop_event.set()
        with self._condition:
            self._condition.notify_all()
            thread = self._thread
            active = self._active_capture
        if thread is None or thread is threading.current_thread():
            return
        thread.join(timeout_s)
        if thread.is_alive():
            # A blocking driver read may only return after release().
            if active is not None:
                try:
                    active.release()
                except Exception:
                    pass
            thread.join(timeout_s)

    def __enter__(self) -> "LatestFrameCapture":
        self.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.stop()
