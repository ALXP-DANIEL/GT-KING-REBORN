"""Minimal synthetic FIP with a literal-only LZ4 block, never a runnable bootloader."""
import hashlib
from pathlib import Path
import runpy
import struct


def first_stage(hooked=True):
    hook = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/hook.py"))["HOOK"]
    raw = b"preboot=" + (hook.encode() if hooked else b"run stock").ljust(147) + b"\0"
    block = bytes([0xf0, len(raw) - 15]) + raw
    entry = bytearray(0x310) + block
    entry[16:20] = b"@AML"
    struct.pack_into("<I", entry, 0x20, len(entry) - 0x290)
    struct.pack_into("<I", entry, 0x28, 0x290)
    entry[0x290:0x294] = b"LZ4C"
    struct.pack_into("<II", entry, 0x298, len(raw), len(block))
    entry[0x30:0x50] = hashlib.sha256(entry[0x290:]).digest()
    header = bytearray(0x11000)
    header[16:20] = b"@AML"
    header[0x10010:0x10014] = bytes.fromhex("010064aa")
    header[0x10020:0x10030] = bytes.fromhex("d6d0eea7fcead54b97829934f234b6e4")
    struct.pack_into("<QQQ", header, 0x10030, 0x1000, len(entry), 0)
    return header + entry
