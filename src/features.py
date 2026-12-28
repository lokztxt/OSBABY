"""Feature extraction for Sign2Speech (shared between training and inference).

Converts raw MediaPipe hand landmark coordinates into normalized, scale-invariant
1D feature vectors suitable for lightweight scikit-learn classifiers on
Raspberry Pi 3.
"""

from __future__ import annotations

import numpy as np

# MediaPipe Hand Landmark indices
WRIST_IDX = 0
MIDDLE_MCP_IDX = 9
FINGERTIP_INDICES = (4, 8, 12, 16, 20)
NUM_LANDMARKS = 21


def normalize_hand_landmarks(
    hand_63: np.ndarray,
    is_left: bool = False,
    use_z: bool = False,
) -> np.ndarray:
    """Normalize 21 hand landmarks (63 values: x, y, z) for a single hand.

    Args:
        hand_63: 1D array of shape (63,) representing 21 (x, y, z) landmarks.
        is_left: If True, flip the x-axis so left hands mirror right hands.
        use_z: If True, include the z coordinate (63 values); otherwise (42 values).

    Returns:
        1D float64 array of shape (42,) if use_z=False, or (63,) if use_z=True.
        Returns an all-zero array if the input is all zeros (no hand detected).
    """
    out_dim = NUM_LANDMARKS * (3 if use_z else 2)
    arr = np.asarray(hand_63, dtype=np.float64)

    if arr.shape != (NUM_LANDMARKS * 3,):
        raise ValueError(f"Expected hand_63 shape (63,), got {arr.shape}")

    # No hand detected in this slot
    if not np.any(arr):
        return np.zeros(out_dim, dtype=np.float64)

    pts = arr.reshape(NUM_LANDMARKS, 3).copy()

    # Translate origin to wrist (landmark 0)
    wrist = pts[WRIST_IDX].copy()
    pts -= wrist

    # Scale by distance from wrist (0) to middle finger MCP (9)
    scale_vec = pts[MIDDLE_MCP_IDX, :3] if use_z else pts[MIDDLE_MCP_IDX, :2]
    scale = float(np.linalg.norm(scale_vec))
    if scale > 1e-8:
        pts /= scale

    # Mirror left hand across x-axis
    if is_left:
        pts[:, 0] = -pts[:, 0]

    coords = pts if use_z else pts[:, :2]
    return coords.reshape(-1)


def _fingertip_distances(norm_hand: np.ndarray, use_z: bool) -> np.ndarray:
    """Compute Euclidean distances from wrist (origin) to the 5 fingertips."""
    if not np.any(norm_hand):
        return np.zeros(len(FINGERTIP_INDICES), dtype=np.float64)

    dims = 3 if use_z else 2
    pts = norm_hand.reshape(NUM_LANDMARKS, dims)
    tips = pts[list(FINGERTIP_INDICES)]
    return np.linalg.norm(tips, axis=1)


def extract_frame_features(
    frame_126: np.ndarray,
    use_z: bool = False,
    add_distances: bool = False,
) -> np.ndarray:
    """Extract normalized features for a single frame with two hand slots (126 values).

    Args:
        frame_126: 1D array of shape (126,), with first hand at [:63] and second at [63:].
        use_z: Whether to include z coordinates.
        add_distances: Whether to append 5 fingertip-to-wrist distances per hand.

    Returns:
        1D float64 feature vector for the frame.
    """
    frame = np.asarray(frame_126, dtype=np.float64)
    if frame.shape != (126,):
        raise ValueError(f"Expected frame_126 shape (126,), got {frame.shape}")

    hand1 = normalize_hand_landmarks(frame[:63], is_left=False, use_z=use_z)
    hand2 = normalize_hand_landmarks(frame[63:], is_left=False, use_z=use_z)

    parts = [hand1]
    if add_distances:
        parts.append(_fingertip_distances(hand1, use_z=use_z))

    parts.append(hand2)
    if add_distances:
        parts.append(_fingertip_distances(hand2, use_z=use_z))

    return np.concatenate(parts)


def extract_sequence_features(
    seq_30x126: np.ndarray,
    mode: str = "mean",
    use_z: bool = False,
    add_distances: bool = False,
) -> np.ndarray:
    """Aggregate a sequence of frames (T, 126) into a single 1D feature vector.

    Args:
        seq_30x126: 2D array of shape (T, 126), e.g., (30, 126).
        mode: Aggregation mode:
            - "mean": Average over non-zero frames (returns zeros if none detected).
            - "last": Use the last non-zero frame (returns zeros if none detected).
            - "flatten": Concatenate all frames into one long vector.
        use_z: Whether to include z coordinates.
        add_distances: Whether to append fingertip-to-wrist distances per hand.

    Returns:
        1D float64 feature vector ready for scikit-learn models.
    """
    seq = np.asarray(seq_30x126, dtype=np.float64)
    if seq.ndim != 2 or seq.shape[1] != 126:
        raise ValueError(f"Expected seq shape (T, 126), got {seq.shape}")

    frame_feats = np.stack(
        [extract_frame_features(f, use_z=use_z, add_distances=add_distances) for f in seq],
        axis=0,
    )

    if mode == "flatten":
        return frame_feats.reshape(-1)

    valid_mask = np.any(frame_feats != 0.0, axis=1)
    if not np.any(valid_mask):
        return np.zeros(frame_feats.shape[1], dtype=np.float64)

    if mode == "mean":
        return frame_feats[valid_mask].mean(axis=0)
    if mode == "last":
        last_idx = int(np.where(valid_mask)[0][-1])
        return frame_feats[last_idx]

    raise ValueError(f"Unsupported mode: {mode!r}. Use 'mean', 'last', or 'flatten'.")


if __name__ == "__main__":
    from pathlib import Path

    data_path = Path("data/raw/X_data.npy")
    X_raw = np.load(data_path)
    print(f"Loaded {data_path} with shape: {X_raw.shape}, dtype: {X_raw.dtype}")

    for mode in ("mean", "last", "flatten"):
        feats = np.stack(
            [extract_sequence_features(seq, mode=mode) for seq in X_raw],
            axis=0,
        )
        print(f"mode={mode:7s} -> output shape: {feats.shape}")

    feats_dist = np.stack(
        [extract_sequence_features(seq, mode="mean", use_z=True, add_distances=True) for seq in X_raw],
        axis=0,
    )
    print(f"mode=mean (use_z=True, add_distances=True) -> output shape: {feats_dist.shape}")
