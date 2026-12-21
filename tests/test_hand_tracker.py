"""Functional tests for the Phase 2 HandTracker wrapper (PC-SIM)."""

from __future__ import annotations

import unittest
from pathlib import Path

import cv2
import numpy as np

from src.hand_tracker import HandTracker

REPO_ROOT = Path(__file__).resolve().parents[1]
MODEL = REPO_ROOT / "models" / "hand_landmarker.task"
SAMPLE = REPO_ROOT / "tests" / "fixtures" / "woman_hands.jpg"


@unittest.skipUnless(MODEL.is_file() and SAMPLE.is_file(), "model or fixture missing")
class HandTrackerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.image_bgr = cv2.imread(str(SAMPLE), cv2.IMREAD_COLOR)
        assert cls.image_bgr is not None
        cls.image_rgb = cv2.cvtColor(cls.image_bgr, cv2.COLOR_BGR2RGB)

    def test_no_hand_returns_empty_list(self) -> None:
        with HandTracker(MODEL, num_hands=1) as tracker:
            result = tracker.detect(np.zeros((240, 320, 3), dtype=np.uint8))
        self.assertEqual(result, [])

    def test_single_hand_returns_21_landmarks(self) -> None:
        with HandTracker(MODEL, num_hands=1) as tracker:
            hands = tracker.detect(self.image_rgb)
        self.assertEqual(len(hands), 1)
        hand = hands[0]
        self.assertEqual(len(hand.landmarks), 21)
        self.assertEqual(len(hand.as_xyz()), 21)
        self.assertIn(hand.handedness, {"Left", "Right"})
        self.assertGreaterEqual(hand.handedness_score, 0.0)
        self.assertLessEqual(hand.handedness_score, 1.0)
        # All coordinates should be finite normalised image coordinates.
        for x, y, z in hand.as_xyz():
            self.assertTrue(np.isfinite([x, y, z]).all())
            self.assertGreaterEqual(x, 0.0)
            self.assertLessEqual(x, 1.0)
            self.assertGreaterEqual(y, 0.0)
            self.assertLessEqual(y, 1.0)
        self.assertEqual(len(hand.world_landmarks), 21)

    def test_two_hand_image_can_return_two_detections(self) -> None:
        with HandTracker(MODEL, num_hands=2) as tracker:
            hands = tracker.detect(self.image_rgb)
        self.assertEqual(len(hands), 2)
        self.assertTrue(all(len(hand.landmarks) == 21 for hand in hands))

    def test_video_mode_requires_increasing_timestamp(self) -> None:
        with HandTracker(MODEL, num_hands=1, running_mode="VIDEO") as tracker:
            with self.assertRaises(ValueError):
                tracker.detect(self.image_rgb)
            first = tracker.detect(self.image_rgb, timestamp_ms=33)
            second = tracker.detect(self.image_rgb, timestamp_ms=66)
            self.assertEqual(len(first), 1)
            self.assertEqual(len(second), 1)
            with self.assertRaises(ValueError):
                tracker.detect(self.image_rgb, timestamp_ms=66)

    def test_bad_input_rejected(self) -> None:
        with HandTracker(MODEL, num_hands=1) as tracker:
            with self.assertRaises(ValueError):
                tracker.detect(np.zeros((240, 320), dtype=np.uint8))
            with self.assertRaises(ValueError):
                tracker.detect(np.zeros((240, 320, 3), dtype=np.float32))


if __name__ == "__main__":
    unittest.main()
