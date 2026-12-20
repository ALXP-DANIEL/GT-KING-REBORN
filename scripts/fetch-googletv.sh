#!/usr/bin/env bash
# Fetch, verify, and bake the ENTIRE MindTheGapps 17.0.0 arm ATV-gtv zip
# into device/beelink/galilei_b922/googletv/prebuilt/ (with auto-generated
# Android.bp and googletv-generated.mk).
#
# Usage:
#   bash scripts/fetch-googletv.sh
#   CACHE_DIR=/path/to/cache bash scripts/fetch-googletv.sh
#   FORCE=1 bash scripts/fetch-googletv.sh
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GTV="$ROOT/device/beelink/galilei_b922/googletv"
MTG_ARCH="${MTG_ARCH:-arm}"
CACHE_DIR="${CACHE_DIR:-$ROOT/.cache/googletv-$MTG_ARCH}"

if [ "$MTG_ARCH" != arm ]; then
  echo "B922 uses 32-bit ARM Android userspace. Use the arm ATV-gtv archive." >&2
  exit 1
fi
mkdir -p "$CACHE_DIR" "$GTV"
STAGE=$(mktemp -d "$GTV/.stage.XXXXXX")
trap 'rm -r -- "$STAGE"' EXIT
mkdir "$STAGE/prebuilt"

if [ -n "${MTG_ZIP:-}" ]; then
  ZIP_PATH="$MTG_ZIP"
  ZIP_NAME="$(basename "$ZIP_PATH")"
  SHA_PATH="$ZIP_PATH.sha256sum"
else
  echo "[googletv] Querying MindTheGapps/17.0.0-arm-ATV releases..."
  read -r ZIP_NAME ZIP_URL SHA_URL < <(
    curl -fsSL --retry 3 https://api.github.com/repos/MindTheGapps/17.0.0-arm-ATV/releases | python3 -c '
import json, re, sys
for rel in json.load(sys.stdin):
    if rel.get("draft") or rel.get("prerelease"):
        continue
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
    for name in assets:
        if re.fullmatch(r"MindTheGapps-17\.0\.0-arm-ATV-gtv-[0-9_]+\.zip", name):
            print(name, assets[name], assets.get(name + ".sha256sum", ""))
            sys.exit(0)
sys.exit("No stable ARM Google TV asset found")
'
  )
  ZIP_PATH="$CACHE_DIR/$ZIP_NAME"
  SHA_PATH="$STAGE/expected.sha256sum"
  [ -n "$SHA_URL" ] || { echo "Missing SHA-256 asset" >&2; exit 1; }
  curl -fsSL --retry 3 -o "$SHA_PATH" "$SHA_URL"
fi

python3 - "$ZIP_PATH" "$SHA_PATH" "${ZIP_URL:-}" "$STAGE/prebuilt" <<'EOF'
import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

archive = pathlib.Path(sys.argv[1])
checksum = pathlib.Path(sys.argv[2])
url = sys.argv[3] if not os.environ.get("MTG_ZIP") else ""
pre = pathlib.Path(sys.argv[4])
sys_root = pre / "system"

if not re.fullmatch(r"MindTheGapps-17\.0\.0-arm-ATV-gtv-[0-9_]+\.zip", archive.name):
    sys.exit("Expected 32-bit ARM Android 17 Google TV archive")
fields = checksum.read_text().split()
if not fields or not re.fullmatch("[0-9a-fA-F]{64}", fields[0]):
    sys.exit("Invalid Google TV SHA-256 file")
expected = fields[0].lower()


def verified(path):
    if not path.is_file():
        return False
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest() == expected


if url and (os.environ.get("FORCE") == "1" or not verified(archive)):
    partial = archive.with_suffix(".zip.part")
    cmd = ["curl", "-fL", "--retry", "3", "--progress-bar", "-o", str(partial)]
    if partial.exists() and not verified(partial):
        result = subprocess.run(cmd + ["-C", "-", url])
        if result.returncode in (33, 36):
            subprocess.run(cmd + [url], check=True)
        else:
            result.check_returncode()
    elif not partial.exists():
        subprocess.run(cmd + [url], check=True)
    if not verified(partial):
        partial.unlink()
        sys.exit("Google TV archive SHA-256 mismatch")
    partial.replace(archive)
elif not url and not verified(archive):
    sys.exit("Google TV archive SHA-256 mismatch")
if url:
    shutil.copyfile(checksum, str(archive) + ".sha256sum")

# Only regular payload files can become Android build inputs.
with zipfile.ZipFile(archive) as bundle:
    # Validate the installer metadata separately from the filename and APK ABIs.
    for metadata in ("build.prop", "overrides"):
        if bundle.namelist().count(metadata) != 1 or bundle.getinfo(metadata).file_size > 65536:
            sys.exit(f"Missing, duplicate or oversized Google TV {metadata}")
    props = dict(line.split("=", 1) for line in bundle.read("build.prop").decode().splitlines()
                 if "=" in line and not line.startswith("#"))
    if props.get("arch") != "arm" or props.get("version") != "37":
        sys.exit("Expected Google TV archive metadata for ARM Android 17 (API 37)")
    requested_overrides = set(bundle.read("overrides").decode().split())
    for entry in bundle.infolist():
        name = entry.filename
        if not name.startswith("system/") or name.startswith("system/addon.d/") or entry.is_dir():
            continue
        if (not re.fullmatch(r"[A-Za-z0-9_./+@,-]+", name)
                or any(part in ("", ".", "..") for part in name.split("/"))
                or stat.S_ISLNK(entry.external_attr >> 16)):
            sys.exit(f"Unsafe Google TV payload path: {name}")
        target = pre / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with bundle.open(entry) as source, target.open("xb") as output:
            shutil.copyfileobj(source, output)

def find_aapt2():
    if os.environ.get("AAPT2"):
        return os.environ["AAPT2"]
    if os.environ.get("TOP"):
        host = "darwin" if sys.platform == "darwin" else "linux"
        tool = pathlib.Path(os.environ["TOP"]) / "prebuilts/sdk/tools" / host / "bin/aapt2"
        if tool.is_file() and os.access(tool, os.X_OK):
            return str(tool)
    return shutil.which("aapt2")


def uses_libraries(apk_path):
    if not aapt2:
        sys.exit("Set AAPT2 to the Android SDK build-tools aapt2 executable")
    result = subprocess.run([aapt2, "dump", "badging", apk_path], capture_output=True,
                            text=True, encoding="utf-8")
    valid_badging = result.returncode == 0 and result.stdout.startswith("package:")
    private_gms_warnings = {
        f"{apk_path}: warn: invalid type name 'LEMON_{name}' for type with ID {number}."
        for number, name in (
            (26, "languages"),
            (27, "transformed_from_plurals"),
            (28, "transformed_from_string"),
        )
    }
    for warning in dict.fromkeys(result.stderr.splitlines()):
        # aapt2's badging parser can report private GMS resource-table names.
        # We only consume manifest libraries; suppress only these known warnings
        # for this APK, and only when badging itself succeeded.
        if (apk_path.name == "PrebuiltGmsCorePano.apk" and valid_badging
                and warning in private_gms_warnings):
            continue
        print(warning, file=sys.stderr)
    if result.returncode or not result.stdout.startswith("package:"):
        sys.exit(f"Unable to read APK manifest: {apk_path.name}")
    required, optional = [], []
    for line in result.stdout.splitlines():
        if not line.startswith("uses-library"):
            continue
        match = re.fullmatch(r"uses-library(-not-required)?:'([A-Za-z0-9_.+-]+)'", line)
        if not match:
            sys.exit(f"Unexpected uses-library declaration in {apk_path.name}: {line}")
        name = match.group(2)
        group = optional if match.group(1) else required
        if name not in group:
            group.append(name)
    return required, optional


aapt2 = find_aapt2()
OVERRIDES = {
    # common_tv.mk includes Catapult, which in turn replaces the two AOSP homes.
    "TVLauncherXPrebuilt": [
        "Catapult", "TvLauncherNoGMS", "TvSampleLeanbackLauncher",
        "TVLauncherNoGMS", "TVRecommendations", "TVRecommendationsNoGMS",
        "Launcher3QuickStep", "TvLauncher", "TVLauncher", "AndroidTVHome",
    ],
    "TVDreamXPrebuilt": ["Backdrop"],
    "LatinIMEGoogleTvPrebuilt": ["LatinIME", "LeanbackIME"],
}

# Archive contents must never be interpolated as arbitrary Soong directives.
unhandled = requested_overrides.difference(*OVERRIDES.values())
if unhandled:
    sys.exit(f"Review new Google TV override targets before installation: {sorted(unhandled)}")

PART_MAP = {
    "product": ("$(TARGET_COPY_OUT_PRODUCT)", "product_specific: true,"),
    "system_ext": ("$(TARGET_COPY_OUT_SYSTEM_EXT)", "system_ext_specific: true,"),
    "system": ("$(TARGET_COPY_OUT_SYSTEM)", None),
}

bp_blocks = [
    "// Auto-generated by scripts/fetch-googletv.sh from MindTheGapps ATV-gtv zip.\n"
]
pkgs = []
copy_files = []
apk_mk = ["LOCAL_PATH := $(call my-dir)"]

for root, _, files in sorted(os.walk(sys_root)):
    for fname in sorted(files):
        fpath = pathlib.Path(root) / fname
        rel_from_sys = fpath.relative_to(sys_root)
        parts = rel_from_sys.parts
        part = parts[0]
        if part not in PART_MAP:
            continue
        out_var, bp_part_flag = PART_MAP[part]
        sub = parts[1:]  # e.g. ('priv-app', 'TVLauncherXPrebuilt', 'TVLauncherXPrebuilt.apk')
        rel_from_pre = fpath.relative_to(pre).as_posix()

        if fname.endswith(".apk"):
            with zipfile.ZipFile(fpath) as apk:
                abis = {name.split("/")[1] for name in apk.namelist()
                        if name.startswith("lib/") and name.endswith(".so")}
                if abis and not abis.intersection({"armeabi-v7a", "armeabi"}):
                    sys.exit(f"{fname} has no 32-bit ARM libraries: {sorted(abis)}")

            required, optional = uses_libraries(fpath)

        # Standard top-level APKs in app/ or priv-app/ -> android_app_import
        if len(sub) == 3 and sub[0] in ("app", "priv-app") and fname.endswith(".apk"):
            mod_name = pathlib.Path(fname).stem
            pkgs.append(mod_name)
            lines = [
                "android_app_import {",
                f'    name: "{mod_name}",',
                f'    apk: "{rel_from_pre}",',
                "    preprocessed: true,",
            ]
            if required:
                lines.append(f"    uses_libs: {json.dumps(required)},")
            if optional:
                lines.append(f"    optional_uses_libs: {json.dumps(optional)},")
            if sub[0] == "priv-app":
                lines.append("    privileged: true,")
            if bp_part_flag:
                lines.append(f"    {bp_part_flag}")
            if mod_name in OVERRIDES:
                ov = ", ".join(f'"{x}"' for x in OVERRIDES[mod_name])
                lines.append(f"    overrides: [{ov}],")
            lines += [
                "    dex_preopt: {",
                "        enabled: false,",
                "    },",
                "}",
                "",
            ]
            bp_blocks.append("\n".join(lines))
        elif fname.endswith(".apk"):
            # Preserve the original overlay and nested package paths.
            module = "B922_" + fpath.stem
            pkgs.append(module)
            apk_mk.extend([
                "include $(CLEAR_VARS)",
                f"LOCAL_MODULE := {module}",
                "LOCAL_MODULE_CLASS := APPS",
                "LOCAL_CERTIFICATE := PRESIGNED",
                "LOCAL_SDK_VERSION := current",
                "LOCAL_DEX_PREOPT := false",
                ("LOCAL_USES_LIBRARIES := " + " ".join(required)).rstrip(),
                ("LOCAL_OPTIONAL_USES_LIBRARIES := " + " ".join(optional)).rstrip(),
                f"LOCAL_SRC_FILES := {rel_from_pre}",
                f"LOCAL_MODULE_PATH := $(PRODUCT_OUT)/{out_var}/{'/'.join(sub[:-1])}",
                f"LOCAL_INSTALLED_MODULE_STEM := {fname}",
                "include $(BUILD_PREBUILT)",
            ])
        else:
            # frameworks/opt/tv/tvsystem installs the SDK library and permission XML.
            if rel_from_pre in {
                "system/system_ext/framework/com.android.libraries.tv.tvsystem.jar",
                "system/system_ext/etc/permissions/com.android.libraries.tv.tvsystem.xml",
            }:
                continue
            dst_sub = "/".join(sub)
            copy_files.append(f"device/beelink/galilei_b922/googletv/prebuilt/{rel_from_pre}:{out_var}/{dst_sub}")

if len(set(pkgs)) != len(pkgs):
    sys.exit("Duplicate Google TV module name")
if not copy_files or not set(OVERRIDES).issubset(pkgs):
    sys.exit("Incomplete Google TV archive")
(pre / "Android.mk").write_text("\n".join(apk_mk) + "\n")
(pre / "Android.bp").write_text("\n".join(bp_blocks))

mk = [
    "# Auto-generated by scripts/fetch-googletv.sh from MindTheGapps ATV-gtv zip.",
    "",
    "PRODUCT_PACKAGES += \\",
    *[f"    {p} \\" for p in pkgs[:-1]],
    f"    {pkgs[-1]}",
    "",
    "PRODUCT_COPY_FILES += \\",
    *[f"    {c} \\" for c in copy_files[:-1]],
    f"    {copy_files[-1]}",
    "",
]
(pre / "googletv-generated.mk").write_text("\n".join(mk))
print(f"[googletv] Generated Android.bp ({len(pkgs)} apps) and googletv-generated.mk ({len(copy_files)} copy files).")
(pre / ".source-sha256").write_text(expected + "  " + archive.name + "\n")
destination = pre.parent.parent / "prebuilt"
old = None
if destination.is_symlink():
    sys.exit("Refusing to replace a symlinked Google TV prebuilt directory")
if destination.exists():
    if not destination.is_dir():
        sys.exit("Expected a Google TV prebuilt directory")
    # Keep any earlier unmanaged build outside the Android source tree.
    if not (destination / ".source-sha256").exists():
        cache = destination.parents[4] / ".cache"
        cache.mkdir(exist_ok=True)
        old = pathlib.Path(tempfile.mkdtemp(prefix="previous-gtv-", dir=cache)) / "prebuilt"
        print(f"[googletv] Saved earlier unmanaged inputs at {old}")
    else:
        old = pre.parent / "previous"
    destination.rename(old)
try:
    pre.rename(destination)
except BaseException:
    if old is not None:
        old.rename(destination)
    raise
EOF
