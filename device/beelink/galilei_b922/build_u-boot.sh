#!/usr/bin/env bash
# Build only the second stage. Stock B922 BL2 supplies DDR training.
set -euo pipefail
device=$(cd "$(dirname "$0")" && pwd)
TOP=${TOP:-$(cd "$device/../../.." && pwd)}
src=${UBOOT_SRC:-$TOP/hardware/amlogic/u-boot}
out="$TOP/out/b922-bl33"
case "$*" in
    ""|--prepare-only) ;;
    *) echo "Usage: $0 [--prepare-only]" >&2; exit 2 ;;
esac
export CROSS_COMPILE=${CROSS_COMPILE:-aarch64-none-elf-}
export CROSS_COMPILE_T32=${CROSS_COMPILE_T32:-arm-none-eabi-}
if [ "$#" = 0 ]; then
    for cc in "${CROSS_COMPILE}gcc" "${CROSS_COMPILE_T32}gcc"; do
        command -v "$cc" >/dev/null || { echo "Missing $cc on PATH" >&2; exit 1; }
    done
fi
mkdir -p "$out"
work=$(mktemp -d "$out/work.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
python3 "$device/gen_b922.py" "$src" "$work/src"
build="$work/src/build"
make -C "$work/src" O="$build" g12b_galilei_b922_v1_defconfig
grep -Fx 'CONFIG_SYS_BOARD="g12b_galilei_b922_v1"' "$build/.config"
grep -Fx 'CONFIG_SYS_CONFIG_NAME="g12b_galilei_b922_v1"' "$build/.config"
if [ "$#" != 0 ]; then
    echo "B922 defconfig passed. No binary produced."
    exit 0
fi
make -C "$work/src" O="$build" -j"${JOBS:-4}" FASTBOOTMODE=1 u-boot.bin
python3 "$device/gen_b922.py" --verify "$build"
mv "$build/u-boot.bin" "$out/u-boot.bin"
echo "Raw B922 BL33 written to $out/u-boot.bin"
