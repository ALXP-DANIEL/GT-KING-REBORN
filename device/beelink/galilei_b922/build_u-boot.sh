#!/bin/bash

# Builds the second-stage LineageOS u-boot (bl33) for galilei_b922.
# The first-stage BL2/DDR4 bootloader stays the B922 stock bootloader
# patched via scripts/patch-b922-bl33-env.py.

set -e

SCRIPT="$(readlink -f "${BASH_SOURCE[0]}")"
DEVICE_DIR="$(dirname "$SCRIPT")"
DEVICE="$(basename "$DEVICE_DIR")"
TOP="$(cd "$DEVICE_DIR/../../.." && pwd)"

BUILDER="$TOP/hardware/amlogic/u-boot_build/build_${DEVICE}.sh"

if [ ! -x "$BUILDER" ]; then
    echo "error: $BUILDER not found or not executable" >&2
    echo "hint: copy/adapt reference/lineage/uboot/build_galilei.sh into hardware/amlogic/u-boot_build/" >&2
    exit 1
fi

cd "$(dirname "$BUILDER")"
exec ./"$(basename "$BUILDER")" "$@"
