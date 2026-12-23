"""Deterministic tests for the latest-frame capture thread.

No physical camera is needed: fake OpenCV captures simulate a fast source,
a finite file, a read failure followed by reconnect, and a blocking driver.
"""

from __future__ import annotations

import threading
import time
import unittest

import numpy as np

from src.capture import CaptureConfig, LatestFrameCapture


class ContinuousFakeCapture:
    def __init__(self, delay_s: float = 0.003, opened: bool = True) -> None:
        self.delay_s = delay_s
        self.opened = opened
        self.calls = 0
        self.released = threading.Event()

    def isOpened(self) -> bool:
        return self.opened and not self.released.is_set()

    def get(self, prop: int) -> float:
        return {3: 64.0, 4: 48.0, 5: 30.0}.get(prop, 0.0)

    def read(self) -> tuple[bool, np.ndarray | None]:
        if self.released.is_set():
            return False, None
        if self.delay_s:
            time.sleep(self.delay_s)
        if self.released.is_set():
            return False, None
        self.calls += 1
        frame = np.full((48, 64, 3), self.calls % 256, dtype=np.uint8)
        return True, frame

    def release(self) -> None:
        self.released.set()


class FiniteFakeCapture:
    def __init__(self) -> None:
        self.next_index = 0
        self.released = threading.Event()

    def isOpened(self) -> bool:
        return True

    def get(self, prop: int) -> float:
        return 0.0

    def read(self) -> tuple[bool, np.ndarray | None]:
        values = (10, 20, 30)
        if self.next_index >= len(values):
            return False, None
        value = values[self.next_index]
        self.next_index += 1
        return True, np.full((8, 8, 3), value, dtype=np.uint8)

    def release(self) -> None:
        self.released.set()


class OneFrameThenFailCapture(FiniteFakeCapture):
    def read(self) -> tuple[bool, np.ndarray | None]:
        if self.next_index == 0:
            self.next_index += 1
            return True, np.full((8, 8, 3), 77, dtype=np.uint8)
        return False, None


class NeverReturnsCapture:
    def __init__(self) -> None:
        self.released = threading.Event()
        self.returned = threading.Event()

    def isOpened(self) -> bool:
        return True

    def get(self, prop: int) -> float:
        return 0.0

    def read(self) -> tuple[bool, np.ndarray | None]:
        self.released.wait(timeout=5.0)
        self.returned.set()
        return False, None

    def release(self) -> None:
        self.released.set()


def wait_until(predicate, timeout_s: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.002)
    return predicate()


class CaptureConfigTests(unittest.TestCase):
    def test_rejects_invalid_settings(self) -> None:
        with self.assertRaises(ValueError):
            CaptureConfig(width=0)
        with self.assertRaises(ValueError):
            CaptureConfig(height=-1)
        with self.assertRaises(ValueError):
            CaptureConfig(fps=0)
        with self.assertRaises(ValueError):
            CaptureConfig(buffer_size=0)
        with self.assertRaises(ValueError):
            CaptureConfig(source="   ")
        with self.assertRaises(ValueError):
            CaptureConfig(backend="not-a-backend")

    def test_device_defaults_to_reconnect_file_does_not(self) -> None:
        self.assertTrue(CaptureConfig(source=0).should_reconnect)
        self.assertFalse(CaptureConfig(source="clip.mp4").should_reconnect)
        self.assertFalse(CaptureConfig(source=0, reconnect=False).should_reconnect)


class LatestFrameCaptureTests(unittest.TestCase):
    def test_reads_newest_frame_and_overwrites_unconsumed_frames(self) -> None:
        fake = ContinuousFakeCapture(delay_s=0.003)
        config = CaptureConfig(source="fake-fast-source", reconnect=False)
        capture = LatestFrameCapture(config, capture_factory=lambda _cfg: fake)
        capture.start()
        try:
            self.assertTrue(wait_until(lambda: capture.stats.frames_captured >= 12))
            packet = capture.read(timeout_s=1.0)
            self.assertIsNotNone(packet)
            assert packet is not None
            self.assertGreater(packet.sequence, 1)
            self.assertEqual(packet.image.shape, (48, 64, 3))
            self.assertEqual(int(packet.image[0, 0, 0]), packet.sequence % 256)
            self.assertEqual(capture.negotiated["width"], 64)
            self.assertGreater(capture.stats.frames_overwritten, 0)
            self.assertEqual(capture.stats.frames_delivered, 1)
            self.assertGreaterEqual(capture.stats.frames_captured, packet.sequence)
        finally:
            capture.stop()
        self.assertFalse(capture.is_running)
        self.assertTrue(fake.released.is_set())
        self.assertTrue(capture.stats.finished)

    def test_context_manager_drains_last_frame_then_returns_none(self) -> None:
        with LatestFrameCapture(
            CaptureConfig(source="fake.mp4"),
            capture_factory=lambda _cfg: FiniteFakeCapture(),
        ) as capture:
            self.assertTrue(wait_until(lambda: capture.stats.finished))
            packet = capture.read(timeout_s=0.5)
            self.assertIsNotNone(packet)
            assert packet is not None
            self.assertEqual(int(packet.image[0, 0, 0]), 30)
            self.assertIsNone(capture.read(timeout_s=0.05))
        self.assertTrue(capture.stats.finished)
        self.assertEqual(capture.stats.loops, 0)

    def test_read_timeout_returns_none_when_no_frame_arrives(self) -> None:
        fake = NeverReturnsCapture()
        capture = LatestFrameCapture(
            CaptureConfig(source=0, reconnect=False),
            capture_factory=lambda _cfg: fake,
        )
        capture.start()
        try:
            started = time.monotonic()
            self.assertIsNone(capture.read(timeout_s=0.05))
            elapsed = time.monotonic() - started
            self.assertGreaterEqual(elapsed, 0.035)
            self.assertLess(elapsed, 0.5)
            self.assertTrue(capture.is_running)
        finally:
            capture.stop(timeout_s=0.05)
        self.assertTrue(fake.returned.is_set())
        self.assertTrue(wait_until(lambda: capture.stats.finished))
        self.assertFalse(capture.is_running)

    def test_device_reconnects_after_read_failure(self) -> None:
        created: list[object] = []

        def factory(_cfg: CaptureConfig):
            if not created:
                cap = OneFrameThenFailCapture()
            else:
                cap = ContinuousFakeCapture(delay_s=0.001)
            created.append(cap)
            return cap

        config = CaptureConfig(source=0, reconnect=True, reconnect_delay_s=0.005)
        with LatestFrameCapture(config, capture_factory=factory) as capture:
            self.assertTrue(
                wait_until(
                    lambda: capture.stats.reconnects >= 1
                    and capture.stats.frames_captured >= 4
                ),
                "capture did not reconnect and deliver new frames",
            )
            self.assertGreaterEqual(len(created), 2)
            self.assertGreaterEqual(capture.stats.read_failures, 1)
            packet = capture.read(timeout_s=0.5)
            self.assertIsNotNone(packet)
        self.assertFalse(capture.is_running)

    def test_cannot_start_twice(self) -> None:
        fake = ContinuousFakeCapture(delay_s=0.001)
        capture = LatestFrameCapture(
            CaptureConfig(source="fake"), capture_factory=lambda _cfg: fake
        )
        capture.start()
        try:
            with self.assertRaises(RuntimeError):
                capture.start()
        finally:
            capture.stop()

    def test_open_failure_marks_file_capture_finished(self) -> None:
        config = CaptureConfig(source="missing.mp4")
        with LatestFrameCapture(config, capture_factory=lambda _cfg: None) as capture:
            self.assertIsNone(capture.read(timeout_s=0.5))
            self.assertTrue(capture.stats.finished)
            self.assertGreaterEqual(capture.stats.reconnect_attempts, 1)


if __name__ == "__main__":
    unittest.main()
