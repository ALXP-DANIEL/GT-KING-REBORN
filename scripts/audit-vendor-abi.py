#!/usr/bin/env python3
"""Inventory Android userspace ELF files in an extracted vendor tree or sparse ext4 image."""
import argparse
from collections import Counter
from pathlib import Path
import struct
import tempfile

from b922_sparse import process_image


def headers(root):
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.is_symlink():
                with path.open("rb") as f:
                    yield str(path.relative_to(root)), f.read(20)
        return
    try:
        import ext4
    except ImportError:
        raise SystemExit("Install the Python ext4 package for image input, or supply a directory")
    with root.open("rb") as src, tempfile.TemporaryFile() as raw:
        sparse = src.read(4) == bytes.fromhex("3aff26ed")
        src.seek(0)
        if sparse:
            process_image(src, raw)
        volume = ext4.Volume(raw if sparse else src)
        def walk(parent):
            for entry, kind in volume.inode_at(parent or "/").opendir():
                if entry.name_str in (".", ".."):
                    continue
                path = parent + "/" + entry.name_str
                if kind == 2:
                    yield from walk(path)
                elif kind == 1:
                    yield path[1:], volume.inode_at(path).open().read(20)
        yield from walk("")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vendor", type=Path)
    parser.add_argument("--all", action="store_true", help="list every userspace ARM ELF")
    args = parser.parse_args()
    counts = Counter()
    for name, h in headers(args.vendor):
        if len(h) != 20 or h[:4] != b"\x7fELF" or h[5] != 1:
            continue
        kind, machine = struct.unpack_from("<HH", h, 16)
        abi = {(1, 40): "arm", (2, 183): "arm64"}.get((h[4], machine))
        if not abi or kind not in (2, 3) or name.endswith(".ko"):
            continue
        counts[abi] += 1
        if args.all or any(k in name.lower() for k in (
                "teec", "tee-supplicant", "secmem", "amavutils", "oemcrypto", "widevine",
                "gralloc", "mali", "composer", "keymaster", "keymint", "videodec")):
            print(f"{abi:5} {name}")
    print(f"ARM userspace ELF files: arm={counts['arm']}, arm64={counts['arm64']}")
    if not counts:
        raise SystemExit("No ARM userspace binaries found")


if __name__ == "__main__":
    main()
