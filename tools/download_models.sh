#!/usr/bin/env bash
# Download the official MediaPipe Hand Landmarker model and a small smoke-test
# image.  Re-running is safe: a file with the expected SHA-256 is kept as-is.
set -euo pipefail

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL_URL="https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
MODEL_SHA256="fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
SAMPLE_URL="https://storage.googleapis.com/mediapipe-tasks/hand_landmarker/woman_hands.jpg"
SAMPLE_SHA256="70cbeb38e198c9862202e0979c21a99b40ca980d3e7b250176c85b1636a40f12"

verify_or_download() {
  local url="$1" dest="$2" expected="$3" actual
  mkdir -p "$(dirname -- "$dest")"
  if [ -f "$dest" ]; then
    actual="$(sha256sum "$dest" | awk '{print $1}')"
    if [ "$actual" = "$expected" ]; then
      echo "KEEP   $dest (sha256 matches)"
      return
    fi
    echo "CHECKSUM MISMATCH: $dest; refusing to overwrite silently" >&2
    return 1
  fi
  curl -fsSL --retry 3 -o "$dest.part" "$url"
  actual="$(sha256sum "$dest.part" | awk '{print $1}')"
  if [ "$actual" != "$expected" ]; then
    echo "Downloaded file checksum mismatch: $actual != $expected" >&2
    rm -f -- "$dest.part"
    return 1
  fi
  mv -- "$dest.part" "$dest"
  echo "FETCH  $dest"
}

verify_or_download "$MODEL_URL" "$REPO_ROOT/models/hand_landmarker.task" "$MODEL_SHA256"
verify_or_download "$SAMPLE_URL" "$REPO_ROOT/tests/fixtures/woman_hands.jpg" "$SAMPLE_SHA256"
