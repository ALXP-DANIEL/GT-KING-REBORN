#!/usr/bin/env python3
"""Put the chainload hook into the stock Beelink u-boot's COMPILED-IN default environment.

    python3 patch-b922-bl33-env.py <stock bootloader.img|u-boot.bin> <aml_encrypt_g12b> <out-dir>

Why: the USB Burning Tool's own u-boot ends every burn with a `saveenv` of the DEFAULT environment
(and the stock u-boot repeats `defenv_reserv` on its first boot), so an `env` partition image in
the package never survives - after the 2026-09-25 flash the box came up with the stock `preboot`,
booted the LineageOS kernel itself (no CPU clock setup -> cpufreq BUG at 1.8 s) and looped until
the hook was re-installed over UART. With the hook as the default `preboot`, every env reset
re-creates it. Nothing else in the bootloader changes: same BL2 (DDR training), BL30/31/32, same
u-boot code; only the 147-byte `preboot=` string inside BL33 is replaced (padded with spaces).

Stock BL33 layout (aml_encrypt_g12b --bl3sig --level v3 --compress lz4, verified byte-for-byte:
re-signing the unmodified decompressed BL33 reproduces the stock LZ4 block exactly):
    +0x000  @AML header (0x290 bytes): +0x20 payload size, +0x28 header size, +0x30 sha256(payload)
    +0x290  "LZ4C" container: blksz, total (decompressed) size, block length, date, hashes (0x80)
    +0x310  one raw LZ4 block
Outputs in <out-dir>: u-boot-stock+hook.bin (u-boot.bin form), bootloader-stock+hook.img (512-byte
prefix, eMMC `bootloader` partition form), sd-hook-test.img (4 MiB raw image for a microSD: the
BootROM boots the card first, so the patched bootloader can be tried without touching the eMMC).
"""
import hashlib
import os
import re
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hook  # noqa: E402  (the one hook definition)

# FIP uses the on-disk UUID byte order. The DDR-stage fingerprint is from
# the first 64 KiB of the unprefixed local SlimboxTV GT-King P0 9.21 image.
BL33_UUID = bytes.fromhex("d6d0eea7fcead54b97829934f234b6e4")
P0_BL2_SHA256 = "42a889d159fd8a148166b1c358e2d9578fe65594e527091cad99fe0c0304a0d8"
AML = b"@AML"
TOC = b"\x01\x00\x64\xaa"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def lz4_block(src, limit):
    out = bytearray()
    i, n = 0, len(src)
    while i < n and len(out) < limit:
        tok = src[i]
        i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                require(i < n, "truncated LZ4 length")
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        require(i + lit <= n and len(out) + lit <= limit, "invalid LZ4 literal length")
        out += src[i:i + lit]
        i += lit
        if i >= n:
            break
        require(i + 2 <= n, "truncated LZ4 offset")
        off = src[i] | (src[i + 1] << 8)
        i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                require(i < n, "truncated LZ4 length")
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        require(0 < off <= len(out) and len(out) + ml <= limit, "invalid LZ4 match")
        for _ in range(ml):
            out.append(out[-off])
    return bytes(out)


def main():
    inspect = len(sys.argv) == 3 and sys.argv[1] in ("--check", "--check-hook")
    hooked = inspect and sys.argv[1] == "--check-hook"
    if inspect:
        src = sys.argv[2]
    elif len(sys.argv) == 4:
        src, tool, outdir = sys.argv[1:]
    else:
        raise SystemExit("usage: patch-b922-bl33-env.py --check INPUT | INPUT TOOL OUTDIR")
    d = open(src, "rb").read()
    if d[0x210:0x214] == AML and d[0x10:0x14] != AML:
        require(not hooked, "factory input must be unprefixed u-boot.bin")
        d = d[0x200:]                                   # bootloader.img form
    require(d[0x10:0x14] == AML and d[0x10010:0x10014] == TOC, "not an Amlogic g12 u-boot.bin")
    # A larger payload elsewhere in the FIP must never become the patch target.
    base = 0x10000
    entries = []
    for i in range(16):
        e = base + 0x10 + 16 + i * 40
        require(e + 16 <= len(d), "truncated FIP table")
        if d[e:e + 16] == bytes(16):
            break
        require(e + 40 <= len(d), "truncated FIP entry")
        off, size, _ = struct.unpack("<QQQ", d[e + 16:e + 40])
        require(base + off + size <= len(d), "FIP entry extends beyond image")
        if size:
            entries.append((d[e:e + 16], base + off, size))
    else:
        raise SystemExit("unterminated FIP table")
    targets = [(start, length) for uid, start, length in entries if uid == BL33_UUID]
    require(len(targets) == 1, "expected exactly one BL33 UUID in FIP")
    off, size = targets[0]
    require(off >= e + 16, "BL33 overlaps FIP table")
    for uid, start, length in entries:
        if uid != BL33_UUID:
            require(start + length <= off or start >= off + size, "BL33 overlaps another FIP entry")
    if not hooked:
        digest = hashlib.sha256(d[:base]).hexdigest()
        require(digest == P0_BL2_SHA256,
                f"unreviewed DDR-stage SHA-256 {digest}. Verify this firmware against B922 P0 before patching.")
    entry = d[off:off + size]
    require(entry[0x10:0x14] == AML and entry[0x290:0x294] == b"LZ4C", "BL33 entry layout unexpected")
    require(len(entry) == size and size >= 0x310, "truncated BL33")
    require(struct.unpack_from("<I", entry, 0x20)[0] == size - 0x290 and
            struct.unpack_from("<I", entry, 0x28)[0] == 0x290, "unexpected BL33 header")
    require(hashlib.sha256(entry[0x290:]).digest() == entry[0x30:0x50], "BL33 payload SHA-256 mismatch")
    total = struct.unpack("<I", entry[0x298:0x29c])[0]
    blen = struct.unpack("<I", entry[0x29c:0x2a0])[0]
    require(0 < total <= 16 * 1024 * 1024 and 0 < blen <= size - 0x310, "invalid BL33 lengths")
    dec = bytearray(lz4_block(entry[0x310:0x310 + blen], total))
    require(len(dec) == total, "decompression short")
    m = re.search(rb"preboot=[^\x00]*", dec)
    require(m and m.end() < len(dec) and dec.count(b"preboot=") == 1, "expected one terminated preboot entry")
    room = m.end() - m.start() - len(b"preboot=")
    new = hook.HOOK.encode()
    require(len(new) <= room, "hook (%d) longer than the stock preboot (%d)" % (len(new), room))
    if hooked:
        require(dec[m.start() + 8:m.end()] == new.ljust(room, b" "),
                "missing or incorrect B922 first-stage chain-load hook")
        return
    print("stock default preboot (%d): %s" % (room, dec[m.start() + 8:m.end()].decode()))
    if inspect:
        print("BL33 payload verified. Hook needs %d bytes, %d available." % (len(new), room))
        return
    dec[m.start():m.end()] = b"preboot=" + new + b" " * (room - len(new))

    os.makedirs(outdir, exist_ok=True)
    raw = os.path.join(outdir, "bl33-stock-hook.bin")
    enc = os.path.join(outdir, "bl33-stock-hook.enc")
    open(raw, "wb").write(dec)
    subprocess.run([tool, "--bl3sig", "--input", raw, "--output", enc, "--level", "v3", "--type", "bl33",
                    "--compress", "lz4"], check=True)
    e = open(enc, "rb").read()
    a = e.find(AML) - 0x10                              # skip the tool's @KEY wrapper
    require(a >= 0 and a + size <= len(e), "missing or incomplete BL33 tool output")
    new_entry = e[a:a + size]
    psize = struct.unpack("<I", new_entry[0x20:0x24])[0]
    hsize = struct.unpack("<I", new_entry[0x28:0x2c])[0]
    require(len(new_entry) == size and hsize == 0x290 and psize == size - 0x290, "entry size changed")
    require(hashlib.sha256(new_entry[hsize:hsize + psize]).digest() == new_entry[0x30:0x50], "payload sha")
    nblen = struct.unpack("<I", new_entry[0x29c:0x2a0])[0]
    check = lz4_block(new_entry[0x310:0x310 + nblen], total)
    require(check == bytes(dec), "re-decompressed image differs")
    out = bytearray(d)
    out[off:off + size] = new_entry
    ub = os.path.join(outdir, "u-boot-stock+hook.bin")
    bl = os.path.join(outdir, "bootloader-stock+hook.img")
    sd = os.path.join(outdir, "sd-hook-test.img")
    open(ub, "wb").write(out)
    open(bl, "wb").write(bytes(512) + out)
    img = bytes(512) + bytes(out)
    open(sd, "wb").write(img + bytes(4 * 1024 * 1024 - len(img)))
    for p in (ub, bl, sd):
        print("%s  %d bytes  sha256 %s" % (os.path.basename(p), os.path.getsize(p), hashlib.sha256(open(p, "rb").read()).hexdigest()))
    print("new default preboot: %s" % re.search(rb"preboot=[^\x00]*", check).group()[8:].decode().strip())


if __name__ == "__main__":
    main()
