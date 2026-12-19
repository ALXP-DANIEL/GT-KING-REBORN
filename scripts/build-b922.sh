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
    PLATFORM="$TOP/kernel/platform/kernel-5.15"
    if [ ! -f "$TOP/.repo/manifests/snippets/kernel-5.15.xml" ]; then
      echo "Run repo init for LineageOS 24.0 first. Missing kernel-5.15 manifest in $TOP." >&2
      exit 1
    fi
    if [ "$(cd "$TOP" && pwd -P)" = "$(cd "$ROOT" && pwd -P)" ]; then
      echo "TOP must be a separate LineageOS checkout" >&2
      exit 1
    fi
    mkdir -p "$TOP/.repo/local_manifests"
    # Existing Lineage checkouts may already include this snippet via roomservice.
    python3 - "$ROOT/local_manifests/galilei_b922.xml" "$TOP/.repo/local_manifests" <<'PYMANIFEST'
from pathlib import Path
import shutil
import tempfile
import sys
import xml.etree.ElementTree as ET

src, directory = map(Path, sys.argv[1:])
dst = directory / src.name
if directory.is_symlink() or dst.is_symlink() or (dst.exists() and not dst.is_file()):
    sys.exit(f"Refusing to replace redirected or non-file manifest: {dst}")
manifest = ET.parse(src)
include = manifest.find("include")
for other in directory.glob("*.xml"):
    if other != dst and any(node.get("name") == include.get("name")
                            for node in ET.parse(other).findall("include")):
        manifest.getroot().remove(include)
        break
payload = ET.tostring(manifest.getroot(), encoding="utf-8", xml_declaration=True)
if not dst.exists() or dst.read_bytes() != payload:
    with tempfile.TemporaryDirectory(prefix=".b922-stage-", dir=directory) as staging:
        staged = Path(staging) / dst.name
        staged.write_bytes(payload)
        if dst.exists():
            backup = Path(tempfile.mkdtemp(prefix="b922-backup-", dir=directory.parent))
            shutil.copy2(dst, backup / dst.name)
            print(f"Previous local manifest saved under {backup}")
        staged.replace(dst)
PYMANIFEST
    echo "[1/3] Installed local manifest: $TOP/.repo/local_manifests/galilei_b922.xml"

    for file in tools/bazel tools/dtbtool/BUILD.bazel tools/dtbtool/dtbTool.c \
        vendor/amlogic/kernel/kernel_platform.bzl \
        vendor/amlogic/common_drivers/arch/arm64/boot/dts/amlogic/mesong12b.dtsi; do
      if [ ! -f "$PLATFORM/$file" ]; then
        echo "Missing $PLATFORM/$file. Run repo sync, then repeat setup."
        exit 0
      fi
    done
    if [ "${WITH_GOOGLETV-true}" = true ]; then
      bash "$ROOT/scripts/fetch-googletv.sh"
      echo "[2/3] Verified Google TV inputs."
    fi
    python3 "$ROOT/scripts/install-b922.py" "$TOP"
    if [ "${WITH_GOOGLETV-true}" = true ]; then
      python3 "$ROOT/scripts/patch-adservices-visibility.py" "$TOP"
    fi
    echo "[3/3] Installed device tree, Kleaf sources, Rev A/B device trees and Google TV dependencies."
    if [ "${WITH_KSU:-false}" = "true" ]; then
      TOP="$TOP" bash "$ROOT/scripts/setup-ksu-next.sh"
    fi
    # The separate optional patch series creates commits in multiple repositories.
    # Setup must leave those repositories untouched.
    ;;

  graphics)
    device="$TOP/device/beelink/galilei_b922"
    vendor="$TOP/vendor/beelink/galilei_b922"
    if [ ! -f "$device/extract-files.py" ] || [ ! -d "$TOP/tools/extract-utils/extract_utils" ]; then
      echo "Run setup in a synced LineageOS tree first." >&2
      exit 1
    fi
    python3 -c 'import sys
if sys.version_info < (3, 10):
    sys.exit("Lineage extract-utils needs Python 3.10 or newer on PATH")'
    if [ -n "${GRAPHICS_SOURCE:-}" ]; then
      inputs=$(python3 "$ROOT/scripts/fetch-b922-graphics.py" --source "$GRAPHICS_SOURCE")
    else
      inputs=$(python3 "$ROOT/scripts/fetch-b922-graphics.py")
    fi
    (cd "$device" && ./extract-files.py --no-cleanup "$inputs")
    python3 "$ROOT/scripts/fetch-b922-graphics.py" --installed "$vendor"
    ;;

  patch-bl)
    BL_IN="${BL_IN:-$ROOT/../RND/stock-p0-b922/unpacked_img/bootloader.PARTITION}"
    ENC_TOOL="${ENC_TOOL:-$TOP/hardware/amlogic/u-boot_build/fip-radxa-zero2/aml_encrypt_g12b}"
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

  build-bl33)
    TOP="$TOP" bash "$ROOT/device/beelink/galilei_b922/build_u-boot.sh" "${@:2}"
    ;;
  prepare-radio)
    python3 "$ROOT/scripts/prepare-radio.py" "${BL33_IN:?Set BL33_IN to a raw B922 second-stage u-boot.bin}" \
        "$TOP/vendor/beelink/galilei_b922/radio"
    ;;

  build|factory)
    if [ "${WITH_GOOGLETV-true}" = true ]; then
      # Reapply after repo sync so Soong can resolve TVDreamX's optional library.
      python3 "$ROOT/scripts/patch-adservices-visibility.py" "$TOP"
    fi
    radio="$TOP/vendor/beelink/galilei_b922/radio"
    targets=(bacon)
    if [ "$CMD" = factory ] || { [ -f "$radio/bootloader.img" ] && [ -f "$radio/bl33.img" ] && [ -f "$radio/misc.img" ]; }; then
      python3 "$ROOT/scripts/prepare-radio.py" --check "$radio"
      targets+=(aml_install aml_upgrade)
    else
      echo "Incomplete factory inputs. Building ROM only."
    fi
    python3 "$ROOT/scripts/fetch-b922-graphics.py" --installed "$TOP/vendor/beelink/galilei_b922"
    cd "$TOP"
    set +u
    # shellcheck disable=SC1091
    source build/envsetup.sh
    breakfast galilei_b922 userdebug
    mka "${targets[@]}"
    ;;

  multidtb)
    OUT_DTB="${OUT_DTB:-$TOP/out/target/product/galilei_b922/multi-dtb-b922.img}"
    DTB_A="$TOP/out/target/product/galilei_b922/obj/KERNEL_OBJ/g12b_s922x_galilei_b922_a.dtb"
    DTB_B="$TOP/out/target/product/galilei_b922/obj/KERNEL_OBJ/g12b_s922x_galilei_b922_b.dtb"
    python3 "$ROOT/scripts/make-b922-multidtb.py" "$OUT_DTB" "$DTB_A" "$DTB_B"
    ;;

  *)
    echo "Usage: TOP=/path/to/lineage-24.0 $0 {setup|graphics|patch-bl|build-bl33|prepare-radio|build|factory|multidtb}" >&2
    exit 1
    ;;
esac
