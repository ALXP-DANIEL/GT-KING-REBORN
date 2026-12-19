#!/usr/bin/env python3
"""Prepare only the two pinned ARM32 graphics files for Lineage extract-utils."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile

REVISION = "121cb4fd14314ee9e9dde242579e51c3ef8f4c2d"
BASE = ("https://raw.githubusercontent.com/TheMuppets/"
        f"proprietary_vendor_radxa_radxa02pro/{REVISION}/proprietary")
FILES = {
    "vendor/lib/egl/libGLES_mali.so": "b65407d2a2eaf55e68fd412b3cf209c1ad97ddfb063ed8137db116596b39a48d",
    "vendor/lib/arm.graphics-V1-ndk_platform.so":
        "90b628f49f45d8e72c36916acc0c33d677bdcf54f4596b6a9b103f7c68a9c756",
}
CACHE = Path(__file__).resolve().parents[1] / ".cache" / "graphics" / REVISION


def verify(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file at {path}")
    h = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    if h.hexdigest() != digest:
        raise ValueError(f"Unexpected SHA-256 for {path}")


def prepare(root, offline):
    for name, digest in FILES.items():
        dest = root / name
        if dest.exists() or offline:
            verify(dest, digest)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
            tmp = Path(stage) / dest.name
            subprocess.run(["curl", "-fsSL", "--retry", "3", "--proto", "=https",
                            "-o", tmp, f"{BASE}/{name}"], check=True)
            verify(tmp, digest)
            tmp.replace(dest)


def check_installed(vendor):
    product = "galilei_b922-vendor.mk"
    for name in (product, "Android.mk", "BoardConfigVendor.mk"):
        content = (vendor / name).read_text()
        active = "\n".join(line.split("#", 1)[0] for line in content.splitlines())
        if name == product:
            packages = set(active.replace("\\", " ").split())
        if re.search(r"\badd-radio-file(?:-sha1-checked)?\s*,|\bINSTALLED_RADIOIMAGE_TARGET\b", active):
            raise ValueError(f"{name} still registers factory firmware for OTA")
    blueprint = (vendor / "Android.bp").read_text()
    for module in ("libGLES_mali", "arm.graphics-V1-ndk_platform", "vendor_lib_hw_vulkan_amlogic_so"):
        if module not in packages or not re.search(r'(?m)^\s*name:\s*"' + re.escape(module) + '"', blueprint):
            raise ValueError(f"Missing generated graphics module {module}")
    prepare(vendor / "proprietary", True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--source", type=Path, help="verify an offline extraction directory")
    inputs.add_argument("--installed", type=Path, help="check the generated B922 vendor tree")
    args = parser.parse_args()
    try:
        if args.installed:
            check_installed(args.installed)
        else:
            root = (args.source or CACHE).resolve()
            prepare(root, args.source is not None)
            print(root)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        action = " Run setup and graphics before building." if args.installed else ""
        parser.exit(1, f"Graphics preparation failed: {exc}.{action}\n")
