#!/usr/bin/env python3
"""Prepare offline B922 factory inputs without modifying an existing radio file."""
from pathlib import Path
import subprocess
import sys

READ_LIMIT = 0x140000
MISC_SIZE = 8 * 1024 * 1024
RECOVERY_ONLY = b"boot-recovery".ljust(64, b"\0") + b"recovery\n"


def check_bl33(path):
    size = path.stat().st_size
    if not 0 < size <= READ_LIMIT:
        raise ValueError(f"{path}: raw BL33 must fit the 0x140000-byte preboot read")
    data = path.read_bytes()
    if data.startswith((b"\x7fELF", b"ANDROID!", b"AML_", b"PK\x03\x04")) or any(
            data[pos:pos+4] == b"@AML" for pos in (0x10, 0x210)):
        raise ValueError(f"{path}: expected a raw second stage, received a container")
    if b"U-Boot " not in data:
        raise ValueError(f"{path}: missing U-Boot version string")
    return data


def check_misc(path):
    if path.stat().st_size != MISC_SIZE:
        raise ValueError(f"{path}: expected an 8 MiB misc image")
    with path.open("rb") as stream:
        if stream.read(len(RECOVERY_ONLY)) != RECOVERY_ONLY:
            raise ValueError(f"{path}: expected only a boot-recovery message")
        zero = bytes(65536)
        while chunk := stream.read(len(zero)):
            if chunk != zero[:len(chunk)]:
                raise ValueError(f"{path}: unexpected recovery arguments or nonzero misc data")


def check_radio(radio, stage=None):
    first = radio / ("u-boot.bin" if stage else "bootloader.img")
    checker = Path(__file__).with_name("patch-b922-bl33-env.py")
    if subprocess.run([sys.executable, checker, "--check-hook", first]).returncode:
        raise ValueError(f"{first}: first-stage validation failed")
    if len(check_bl33(radio / "bl33.img")) % 4096:
        raise ValueError("Staged bl33.img must be 4 KiB aligned")
    if stage != "upgrade":
        check_misc(radio / "misc.img")


def prepare(src, radio):
    raw = check_bl33(src)
    padded = raw + bytes(-len(raw) % 4096)
    bl33 = radio / "bl33.img"
    misc = radio / "misc.img"
    if misc.exists():
        check_misc(misc)
    if bl33.exists() and check_bl33(bl33) != padded:
        raise ValueError(f"{bl33}: refusing to replace a different second stage")
    radio.mkdir(parents=True, exist_ok=True)
    if not bl33.exists():
        with bl33.open("xb") as f:
            f.write(padded)
    if not misc.exists():
        # Android bootloader_message has two 32-byte command/status fields,
        # followed by recovery arguments. No wipe argument is requested.
        with misc.open("xb") as f:
            f.write(RECOVERY_ONLY)
            f.truncate(MISC_SIZE)
    check_misc(misc)
    print(f"Prepared {bl33} and {misc}. Board compatibility requires hardware verification.")


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "--staged" and sys.argv[3] in ("install", "upgrade"):
            check_radio(Path(sys.argv[2]), sys.argv[3])
        elif len(sys.argv) != 3 or sys.argv[1] == "--staged":
            raise SystemExit("usage: prepare-radio.py RAW_BL33|--check RADIO_DIR "
                             "or --staged DIRECTORY install|upgrade")
        elif sys.argv[1] == "--check":
            check_radio(Path(sys.argv[2]))
        else:
            prepare(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
