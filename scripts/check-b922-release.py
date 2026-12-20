#!/usr/bin/env python3
"""Inspect matching non-A/B target files and OTA without extracting the ROM."""
import argparse
from collections import Counter
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

SCRIPT = "META-INF/com/google/android/updater-script"
METADATA = "META-INF/com/android/metadata"
FACTORY = {"bootloader.img", "bl33.img", "misc.img", "u-boot.bin",
           "aml_install_package.img", "aml_upgrade_package.img"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(archive, name, limit):
    entry = archive.getinfo(name)
    require(0 < entry.file_size <= limit, f"Invalid size for {name}")
    return archive.read(entry)


def inspect_vbmeta(data, strict):
    # libavb/avb_vbmeta_image.h, big-endian AvbVBMetaImageHeader.
    require(len(data) >= 256 and data[:4] == b"AVB0", "Invalid AVB header")
    auth, aux, algorithm = struct.unpack_from(">QQI", data, 12)
    flags, = struct.unpack_from(">I", data, 120)
    require(auth % 64 == aux % 64 == 0 and 256 + auth + aux <= len(data),
            "Invalid AVB block lengths")
    require(not flags & ~3, "Unknown AVB flags")
    require(algorithm <= 6, "Unknown AVB algorithm")
    if algorithm:
        rsa_bytes = 256 << ((algorithm - 1) % 3)
        digest_bytes = 32 if algorithm <= 3 else 64
        for offset, limit, expected, field in (
                (32, auth, digest_bytes, "hash"),
                (48, auth, rsa_bytes, "signature"),
                (64, aux, 8 + 2 * rsa_bytes, "public key")):
            start, length = struct.unpack_from(">QQ", data, offset)
            require(length == expected and start + length <= limit, f"Invalid AVB {field} extent")
    print(f"AVB header flags={flags} algorithm={algorithm}")
    warnings = []
    if not algorithm:
        warnings.append("unsigned vbmeta")
    if flags & 1:
        warnings.append("hashtree disabled")
    if flags & 2:
        warnings.append("verification disabled")
    if warnings:
        message = "AVB warning: " + ", ".join(warnings)
        require(not strict, message)
        print(message, file=sys.stderr)


def check_modules(target):
    """Check the flat vendor insmod paths and the generated module load lists."""
    device = Path(__file__).resolve().parents[1] / "device/beelink/galilei_b922"
    media = read(target, "VENDOR/etc/init/hw/init.amlogic.media.rc", 1 << 20).decode()
    decoders = set(re.findall(r"(?m)^\s*insmod\s+/vendor/lib/modules/([^/\s]+\.ko)\b", media))
    for name in ("decoder_common", "amvdec_mh264", "amvdec_h265", "amvdec_vp9"):
        require(name + ".ko" in decoders, f"Missing media init command for {name}")
    paths = set(target.namelist())
    for name in sorted(decoders | {"mali_kbase.ko"}):
        path = "VENDOR_DLKM/lib/modules/" + name
        require(path in paths and target.getinfo(path).file_size, f"Missing {path}")

    for partition, source in (("VENDOR_DLKM", "vendor_dlkm"), ("RECOVERY/RAMDISK", "ramdisk"),
                              ("SYSTEM_DLKM", None)):
        prefix = partition + "/lib/modules/"
        entries = {path[len(prefix):] for path in paths if path.startswith(prefix)}
        lists = [path for path in entries if Path(path).name == "modules.load"]
        require(len(lists) == 1, f"Expected one {partition} modules.load")
        base = Path(lists[0]).parent
        loaded = set()
        for line in read(target, prefix + lists[0], 1 << 20).decode().splitlines():
            name = line.partition("#")[0].strip()
            if not name:
                continue
            path = (base / name).as_posix()
            require(path in entries and target.getinfo(prefix + path).file_size,
                    f"Missing {partition} load entry {path}")
            loaded.add(Path(name).name)
        required = (set((device / f"{source}.modules.load").read_text().split())
                    if source else {"zsmalloc.ko", "zram.ko"})
        require(not required - loaded, f"{partition} omitted {sorted(required - loaded)}")


def check_tee(target):
    """Validate the selected B922 vendor payload before release."""
    source = Path(__file__).resolve().parents[1] / "device/beelink/galilei_b922/tee"
    stock = ["bin/tee-supplicant", "lib/libamavutils.so", "lib/libsecmem.so",
             "lib/liboemcrypto_vendor.so"]
    apps = sorted((source / "lib/teetz").glob("*.ta"))
    require(len(apps) == 6, "Expected six B922 trusted applications in source")
    paths = set(target.namelist())
    for name in stock + [str(p.relative_to(source)) for p in apps]:
        path = "VENDOR/" + name
        require(path in paths, f"Missing {path}")
        require(read(target, path, 16 << 20) == (source / name).read_bytes(),
                f"Stock TEE file mismatch {path}")
    for name in ("libteec", "liboemcrypto", "libsecmem_shim"):
        path = f"VENDOR/lib/{name}.so"
        require(path in paths, f"Missing {path}")
        data = read(target, path, 16 << 20)
        require(len(data) >= 52 and data[:6] == b"\x7fELF\x01\x01"
                and struct.unpack_from("<HH", data, 16) == (3, 40),
                f"Expected ARM32 shared library {path}")
    for name in ("etc/init/tee-supplicant.rc", "apex/com.google.android.widevine.nonupdatable.apex"):
        path = "VENDOR/" + name
        require(path in paths and target.getinfo(path).file_size, f"Missing or empty {path}")


def check(target, ota, strict=False):
    for archive in (target, ota):
        for name, count in Counter(archive.namelist()).items():
            require(count == 1, f"Duplicate ZIP entry {name}")
            if archive is ota or name.startswith("RADIO/"):
                require(name.split("/")[-1].lower() not in FACTORY,
                        f"Factory input in update path: {name}")
    info = read(target, "META/dynamic_partitions_info.txt", 65536).decode().splitlines()
    for key, size in (("super_partition_size", 3076),
                      ("super_amlogic_dynamic_partitions_group_size", 3072)):
        values = [line.split("=", 1)[1].strip() for line in info if line.startswith(key + "=")]
        require(values == [str(size << 20)], f"Unexpected B922 {key}: {values}")
    check_modules(target)
    check_tee(target)
    metadata = read(ota, METADATA, 65536).decode().splitlines()
    require("pre-device=galilei_b922" in metadata, "Wrong or missing OTA device")
    script = read(ota, SCRIPT, 4 << 20).decode()
    for path in ("/by-name/bootloader", "/by-name/bl33", "/mmcblk0boot",
                 "/by-name/rsv", "/by-name/tee", "/by-name/cri_data"):
        require(path not in script, f"Unexpected OTA partition reference: {path}")
    limits = {"dtb.img": 256 << 10, "dtbo.img": 8 << 20, "vbmeta.img": 2 << 20}
    if "RADIO/logo.img" in target.namelist():
        limits["logo.img"] = 8 << 20
    for image, limit in limits.items():
        folder = "RADIO/" if image in ("dtb.img", "logo.img") else "IMAGES/"
        data = read(target, folder + image, limit)
        require(data == read(ota, image, len(data)), f"OTA mismatch for {image}")
        dest = "/tmp/dtb.img" if image == "dtb.img" else "/dev/block/by-name/" + image[:-4]
        extract = f'package_extract_file("{image}", "{dest}") || abort('
        require(script.count(extract) == 1 and script.count(f'package_extract_file("{image}"') == 1,
                f"Wrong destination or unchecked extraction for {image}")
        if image == "dtb.img":
            write = ('run_program("/system/bin/dd", "if=/tmp/dtb.img", "of=/dev/dtb", '
                     '"bs=1k", "count=256") == "0" || abort(')
            require(script.count(write) == 1 and script.index(write) > script.index(extract),
                    "Missing or unchecked DTB write")
        if image == "vbmeta.img":
            inspect_vbmeta(data, strict)
        if image == "dtb.img":
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / image
                path.write_bytes(data)
                subprocess.run([sys.executable, Path(__file__).with_name("make-b922-multidtb.py"),
                                "--check", path], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target_files")
    parser.add_argument("ota")
    parser.add_argument("--strict-avb-header", action="store_true",
                        help="reject unsigned vbmeta and disable flags (no signature verification)")
    args = parser.parse_args()
    try:
        with ZipFile(args.target_files) as target, ZipFile(args.ota) as ota:
            check(target, ota, args.strict_avb_header)
    except (BadZipFile, KeyError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"B922 release check failed: {exc}\n")
    print("B922 module inventory, OTA device, factory exclusions and DTB, DTBO and vbmeta checks passed")
