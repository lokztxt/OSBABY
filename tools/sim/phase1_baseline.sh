#!/usr/bin/env bash
# Collect a reproducible Phase 1 baseline for the WSL simulation environment.
# This is PC-lab evidence only. It is NOT a Raspberry Pi benchmark.
set -u

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
OUT="${1:-$REPO_ROOT/docs/evidence/phase1_baseline.txt}"
mkdir -p "$(dirname -- "$OUT")"

section() { printf '\n## %s\n' "$1"; }
have() { command -v "$1" >/dev/null 2>&1; }

{
  echo "# Phase 1 simulation baseline"
  echo "captured_at=$(date --iso-8601=seconds)"
  echo "simulation=WSL2 PC lab; results are NOT Raspberry Pi measurements"

  section "identity"
  echo "user=$(id -un)"
  echo "hostname=$(hostname)"
  id
  pwd

  section "architecture"
  uname -a
  echo "machine=$(uname -m)"

  section "os-release"
  if [ -r /etc/os-release ]; then
    grep -E '^(PRETTY_NAME|VERSION_ID|VERSION_CODENAME|ID)=' /etc/os-release
  fi

  section "cpu"
  if have lscpu; then
    lscpu | grep -E '^(Architecture|CPU\(s\)|Model name|Thread\(s\) per core|Core\(s\) per socket):' || true
  fi

  section "memory"
  free -h
  if have swapon; then swapon --show || true; fi

  section "disk"
  df -h "$REPO_ROOT"

  section "pid1_and_systemd"
  echo "pid1=$(ps -p 1 -o comm=)"
  if have systemctl; then
    echo "systemd_state=$(systemctl is-system-running 2>&1 || true)"
    systemctl --version | head -n 1
  else
    echo "systemctl=MISSING"
  fi

  section "groups"
  id -nG

  section "tools"
  for tool in git python3 pip3 htop v4l2-ctl aplay fswebcam espeak-ng ffmpeg; do
    path="$(command -v "$tool" 2>/dev/null || true)"
    if [ -n "$path" ]; then
      printf '%-12s %s\n' "$tool" "$path"
    else
      printf '%-12s %s\n' "$tool" "MISSING"
    fi
  done
  git --version
  python3 --version
  espeak-ng --version | head -n 1
  ffmpeg -version | head -n 1

  section "simulated_pi_hardware_checks"
  echo "NOTE: the following absence is EXPECTED in WSL and must be repeated on the real Pi."
  for dev in /dev/video0 /dev/vchiq; do
    if [ -e "$dev" ]; then echo "$dev=present"; else echo "$dev=ABSENT"; fi
  done
  if compgen -G '/dev/snd/pcmC*D*' >/dev/null; then
    echo "alsa_playback_devices=present"
  else
    echo "alsa_playback_devices=ABSENT"
  fi
  echo "aplay_probe=$(aplay -l 2>&1 | head -n 1 || true)"
  echo "v4l2_probe=$(v4l2-ctl --list-devices 2>&1 | head -n 1 || true)"
  for pi_tool in vcgencmd raspi-config dphys-swapfile; do
    if have "$pi_tool"; then echo "$pi_tool=present"; else echo "$pi_tool=ABSENT"; fi
  done
  echo "vcgencmd_temperature=NOT_AVAILABLE_ON_PC"
  echo "vcgencmd_throttled=NOT_AVAILABLE_ON_PC"

  section "result"
  echo "classification=SIMULATION_ONLY"
  echo "use_for=learning commands, recording baseline format, practising documentation"
  echo "do_not_use_for=Pi 3 performance gate, thermal safety, camera/audio hardware acceptance"
} >"$OUT"

cat "$OUT"
