#!/usr/bin/env bash
# End-to-end Linux build-host setup & build helper for Beelink GT-King B922 (LineageOS 24.0 / kernel-5.15).
#
# Usage:
#   TOP=~/android/lineage-24.0 bash scripts/build-b922.sh setup
#   TOP=~/android/lineage-24.0 BL_IN=/path/to/bootloader.PARTITION bash scripts/build-b922.sh patch-bl
#   TOP=~/android/lineage-24.0 bash scripts/build-b922.sh build
#   TOP=~/android/lineage-24.0 bash scripts/build-b922.sh multidtb
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOP="${TOP:?Set TOP=/path/to/lineage-24.0}"
CMD="${1:-setup}"

case "$CMD" in
  setup)
    mkdir -p "$TOP/.repo/local_manifests"
    cp -f "$ROOT/local_manifests/galilei_b922.xml" "$TOP/.repo/local_manifests/galilei_b922.xml"
    echo "[1/3] Installed local manifest: $TOP/.repo/local_manifests/galilei_b922.xml"

    mkdir -p "$TOP/device/beelink" "$TOP/kernel/platform/kernel-5.15/vendor/beelink"
    rm -rf "$TOP/device/beelink/galilei_b922" "$TOP/kernel/platform/kernel-5.15/vendor/beelink/galilei_b922-build"
    cp -a "$ROOT/device/beelink/galilei_b922" "$TOP/device/beelink/galilei_b922"
    cp -a "$ROOT/kernel/beelink/galilei_b922-build" "$TOP/kernel/platform/kernel-5.15/vendor/beelink/galilei_b922-build"
    echo "[2/3] Installed device tree and kernel-5.15 Kleaf build dir (real copies, not symlinks)."

    DTS_DST="$TOP/kernel/platform/kernel-5.15/vendor/amlogic/common_drivers/arch/arm64/boot/dts/amlogic"
    if [ -d "$DTS_DST" ]; then
      cp -f "$ROOT/kernel/beelink/galilei_b922-build/dts/"*.dts* "$DTS_DST/"
      echo "[3/3] Copied B922 Rev A/B 5.15 DTS files into $DTS_DST"
    else
      echo "[3/3] Note: $DTS_DST does not exist yet — run 'repo sync' then re-run 'setup' to copy DTS files."
    fi
    bash "$ROOT/scripts/fetch-googletv.sh"
    if [ "${WITH_KSU:-false}" = "true" ]; then
      TOP="$TOP" bash "$ROOT/scripts/setup-ksu-next.sh"
    fi
    if [ -d "$TOP/frameworks/base" ]; then
      TOP="$TOP" bash "$ROOT/scripts/apply-spoofing-hub.sh"
    fi
    ;;

  patch-bl)
    BL_IN="${BL_IN:-$ROOT/../RND/stock-p0-b922/unpacked_img/bootloader.PARTITION}"
    ENC_TOOL="${ENC_TOOL:-$TOP/hardware/amlogic/u-boot/fip/g12b/aml_encrypt_g12b}"
    OUT_DIR="${OUT_DIR:-$TOP/out/b922-patched-bl}"
    if [ ! -f "$BL_IN" ]; then
      echo "ERROR: B922 stock bootloader not found at $BL_IN (set BL_IN=...)" >&2
      exit 1
    fi
    if [ ! -x "$ENC_TOOL" ]; then
      echo "ERROR: aml_encrypt_g12b not found at $ENC_TOOL (set ENC_TOOL=...)" >&2
      exit 1
    fi
    python3 "$ROOT/scripts/patch-b922-bl33-env.py" "$BL_IN" "$ENC_TOOL" "$OUT_DIR"
    mkdir -p "$TOP/vendor/beelink/galilei_b922/radio"
    cp -f "$OUT_DIR/u-boot-stock+hook.bin" "$TOP/vendor/beelink/galilei_b922/radio/bootloader.img"
    echo "Installed patched B922 DDR4 bootloader -> $TOP/vendor/beelink/galilei_b922/radio/bootloader.img"
    ;;

  build)
    cd "$TOP"
    set +u
    # shellcheck disable=SC1091
    source build/envsetup.sh
    breakfast galilei_b922 userdebug
    set -u
    mka bacon aml_upgrade
    ;;

  multidtb)
    OUT_DTB="${OUT_DTB:-$TOP/out/target/product/galilei_b922/multi-dtb-b922.img}"
    DTB_A="$TOP/out/target/product/galilei_b922/obj/KERNEL_OBJ/g12b_s922x_galilei_b922_a.dtb"
    DTB_B="$TOP/out/target/product/galilei_b922/obj/KERNEL_OBJ/g12b_s922x_galilei_b922_b.dtb"
    python3 "$ROOT/scripts/make-b922-multidtb.py" "$OUT_DTB" "$DTB_A" "$DTB_B"
    ;;

  *)
    echo "Usage: TOP=/path/to/lineage-24.0 $0 {setup|patch-bl|build|multidtb}" >&2
    exit 1
    ;;
esac
