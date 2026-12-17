#!/usr/bin/env bash
# Integrate (or remove) KernelSU-Next in Amlogic GKI kernel-5.15 for galilei_b922.
#
# Usage:
#   TOP=~/android/lineage-24.0 bash scripts/setup-ksu-next.sh
#   TOP=~/android/lineage-24.0 KSU_REF=next bash scripts/setup-ksu-next.sh
#   TOP=~/android/lineage-24.0 bash scripts/setup-ksu-next.sh --cleanup
#
set -euo pipefail

TOP="${TOP:?Set TOP=/path/to/lineage-24.0}"
KDIR="$TOP/kernel/platform/kernel-5.15/vendor/amlogic/kernel"
SETUP_URL="https://raw.githubusercontent.com/KernelSU-Next/KernelSU-Next/next/kernel/setup.sh"

if [ ! -d "$KDIR/drivers" ]; then
  echo "ERROR: Amlogic kernel-5.15 tree not found at $KDIR (run repo sync first)." >&2
  exit 1
fi

cd "$KDIR"
if [ "${1:-}" = "--cleanup" ]; then
  echo "[ksu-next] Removing KernelSU-Next from $KDIR..."
  curl -fsSL "$SETUP_URL" | bash -s -- --cleanup
  exit 0
fi

echo "[ksu-next] Installing KernelSU-Next (${KSU_REF:-latest tag}) into $KDIR..."
if [ -n "${KSU_REF:-}" ]; then
  curl -fsSL "$SETUP_URL" | bash -s -- "$KSU_REF"
else
  curl -fsSL "$SETUP_URL" | bash -
fi

echo "[ksu-next] Done. build.config.galilei_b922 will auto-merge ksu.fragment (CONFIG_KSU=y)."
