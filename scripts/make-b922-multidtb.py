#!/usr/bin/env python3
"""Pack the B922 Rev A and Rev B FDTs into an Amlogic multi-DTB v2 image."""
from pathlib import Path
import gzip
import struct
import sys


# Ordered by part-N phandles. The first eleven entries match both stock DTBs.
LAYOUT = (
    ("logo", 8), ("recovery", 24), ("misc", 8), ("dtbo", 8), ("cri_data", 8),
    ("param", 16), ("boot", 16), ("rsv", 16), ("metadata", 16), ("vbmeta", 2),
    ("tee", 32), ("frp", 2), ("bl33", 2), ("super", 3076), ("cache", 1120),
    ("data", None),
)


def dt_id(d):
    """Read the FDT structure directly so factory builds need no host libfdt."""
    start, strings = struct.unpack_from(">II", d, 8)
    names_len, size = struct.unpack_from(">II", d, 32)
    if not (40 <= start <= start + size <= strings <= strings + names_len <= len(d)):
        raise SystemExit("invalid FDT block bounds")
    names = d[strings:strings + names_len]
    block = d[start:start + size]
    nodes = {}
    stack = []
    pos = 0
    while pos + 4 <= size:
        token, = struct.unpack_from(">I", block, pos)
        pos += 4
        if token == 4:  # NOP
            continue
        if token == 1:  # BEGIN_NODE
            end = block.find(b"\0", pos)
            if end < 0 or len(stack) >= 128:
                raise SystemExit("invalid FDT node")
            name = block[pos:end]
            if bool(name) != bool(stack) or b"/" in name:
                raise SystemExit("invalid FDT node name")
            stack.append(name)
            path = b"/".join(stack)
            if path in nodes:
                raise SystemExit("duplicate FDT node")
            nodes[path] = {}
            pos = (end + 4) & ~3
        elif token == 2 and stack:  # END_NODE
            stack.pop()
        elif token == 3 and stack and pos + 8 <= size:  # PROP
            length, offset = struct.unpack_from(">II", block, pos)
            pos += 8
            end = names.find(b"\0", offset)
            if end <= offset or pos + length > size:
                raise SystemExit("invalid FDT property")
            key = names[offset:end]
            props = nodes[b"/".join(stack)]
            if key in props:
                raise SystemExit("duplicate FDT property")
            props[key] = block[pos:pos + length]
            pos += (length + 3) & ~3
        elif token == 9 and not stack:
            break
        else:
            raise SystemExit("invalid FDT structure")
    else:
        raise SystemExit("unterminated FDT structure")

    value = nodes.get(b"", {}).get(b"amlogic-dt-id")
    if value not in (b"g12b_w400_a\0", b"g12b_w400_b\0"):
        raise SystemExit("unexpected B922 amlogic-dt-id")
    table = nodes.get(b"/partitions", {})
    if table.get(b"parts") != struct.pack(">I", len(LAYOUT)):
        raise SystemExit("unexpected B922 partition count")
    seen = set()
    for index, (name, mib) in enumerate(LAYOUT):
        props = nodes.get(b"/partitions/" + name.encode(), {})
        handle = props.get(b"phandle", b"")
        expected = struct.pack(">Q", mib << 20) if mib else b"\xff" * 8
        # U-Boot switches to a 1 MiB gap when mask bit 0x100 is set.
        mask = {"cri_data": 2, "param": 2, "cache": 2, "data": 4}.get(name, 1)
        if (len(handle) != 4 or handle in seen or handle in (bytes(4), b"\xff" * 4)
                or table.get(f"part-{index}".encode()) != handle
                or props.get(b"pname") != name.encode() + b"\0"
                or props.get(b"mask") != struct.pack(">I", mask)
                or props.get(b"size") != expected):
            raise SystemExit(f"invalid B922 partition {index} ({name})")
        seen.add(handle)
    return value[:-1].decode()


def field(s):
    s = s.encode().ljust(16, b" ")
    return b"".join(s[i:i+4][::-1] for i in range(0, 16, 4))  # u32 words, text order -> LE bytes

def validate(path):
    """Check the installed Kleaf image without changing its encoding or order."""
    path = Path(path)
    if not 0 < path.stat().st_size <= 262144:
        raise SystemExit("invalid B922 DTB partition image size")
    img = path.read_bytes()
    if img.startswith(bytes.fromhex("1f8b")):
        with gzip.open(path, "rb") as stream:
            img = stream.read(1048577)
        if len(img) > 1048576:
            raise SystemExit("unexpectedly large uncompressed multi-DTB")
    if not img.startswith(struct.pack("<4sII", b"AML_", 2, 2)) or len(img) < 124:
        raise SystemExit("expected AML v2 image with two DTBs")
    revisions = set()
    end = 2048
    for pos in (12, 68):
        offset, size = struct.unpack_from("<II", img, pos + 48)
        if offset < end or offset % 2048 or size < 40 or offset + size > len(img):
            raise SystemExit("invalid or overlapping DTB entry")
        end = offset + size
        magic, length = struct.unpack_from(">II", img, offset)
        if magic != 0xd00dfeed or not 40 <= length <= size:
            raise SystemExit("invalid embedded FDT")
        ident = dt_id(img[offset:offset + length])
        if img[pos:pos + 48] != b"".join(field(x) for x in ident.split("_")):
            raise SystemExit("DTB entry ID differs from embedded FDT")
        revisions.add(ident)
    if revisions != {"g12b_w400_a", "g12b_w400_b"}:
        raise SystemExit("missing B922 revision")


def pack(out, paths):
    dtbs = []
    if len(paths) != 2:
        raise SystemExit("expected Rev A and Rev B DTBs")
    for p, revision in zip(paths, "ab"):
        d = Path(p).read_bytes()
        if len(d) < 40 or d[:4] != bytes.fromhex("d00dfeed"):
            raise SystemExit(f"{p}: invalid FDT header")
        totalsize = struct.unpack(">I", d[4:8])[0]
        if not 40 <= totalsize <= len(d):
            raise SystemExit(f"{p}: invalid FDT size")
        if dt_id(d[:totalsize]) != "g12b_w400_" + revision:
            raise SystemExit(f"{p}: expected revision {revision}")
        dtbs.append(d[:totalsize])
    hdr = b"AML_" + struct.pack("<II", 2, len(dtbs))
    off = 0x800
    entries = b""; body = b""
    for p, d in zip(paths, dtbs):
        soc, plat, vari = dt_id(d).split("_", 2)
        size = (len(d) + 2047) // 2048 * 2048
        entries += field(soc) + field(plat) + field(vari) + struct.pack("<II", off, size)
        body += d + b"\0" * (size - len(d))
        print(f"  {p}: {soc}/{plat}/{vari} at 0x{off:x} size 0x{size:x} (fdt {len(d)})")
        off += size
    head = hdr + entries
    assert len(head) <= 0x800
    img = head + b"\0" * (0x800 - len(head)) + body
    if len(img) > 262144:
        raise SystemExit("multi-DTB exceeds the 256 KiB B922 DTB partition")
    Path(out).write_bytes(img)
    print(f"{out}: {len(img)} bytes, {len(dtbs)} dtbs")


def check_factory(directory, mode):
    """Check staged images against the same limits as the two embedded DTBs."""
    from b922_sparse import process_image

    directory = Path(directory)
    validate(directory / "dtb.img")
    partitions = ["boot", "recovery", "dtbo", "logo", "vbmeta", "super", "bl33"]
    if mode == "install":
        partitions.append("misc")
    for name in partitions:
        path = directory / (name + ".img")
        try:
            with path.open("rb") as src:
                length = process_image(src)
        except ValueError as exc:
            raise SystemExit(f"{path}: {exc}") from exc
        limit = dict(LAYOUT)[name] << 20
        if not 0 < length <= limit:
            raise SystemExit(f"{path} has {length} expanded bytes, partition limit is {limit}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--check-factory":
        if sys.argv[3] not in ("install", "upgrade"):
            raise SystemExit("expected install or upgrade")
        check_factory(sys.argv[2], sys.argv[3])
        sys.exit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        validate(sys.argv[2])
        sys.exit(0)
    if len(sys.argv) != 4:
        raise SystemExit("usage: make-b922-multidtb.py OUT A.dtb B.dtb")
    pack(sys.argv[1], sys.argv[2:])
