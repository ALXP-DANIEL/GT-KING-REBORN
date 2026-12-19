"""Walk Android sparse images without materializing them for size checks."""
import struct

RAW, FILL, SKIP, CRC = range(0xcac1, 0xcac5)


def process_image(src, out=None):
    """Return expanded bytes. Optionally expand sparse input into an empty file."""
    size = src.seek(0, 2)
    src.seek(0)
    header = src.read(28)
    if not header.startswith(bytes.fromhex("3aff26ed")):
        src.seek(0)
        return size
    if len(header) != 28:
        raise ValueError("truncated sparse header")
    _, major, _, head, chunk, block, blocks, count, _ = struct.unpack("<I4H4I", header)
    if (major != 1 or head < 28 or chunk < 12 or not block or block % 4
            or not count or not blocks or head + count * chunk > size):
        raise ValueError("invalid sparse image header")
    src.seek(head)
    expanded = 0
    for _ in range(count):
        start = src.tell()
        if start + chunk > size:
            raise ValueError("truncated sparse chunk header")
        tag, _, n, stored = struct.unpack("<HHII", src.read(12))
        length = n * block
        payload = {RAW: length, FILL: 4, SKIP: 0, CRC: 4}.get(tag)
        if (payload is None or stored != chunk + payload or start + stored > size
                or (tag == CRC and n) or expanded + length > blocks * block):
            raise ValueError("invalid sparse chunk or expanded length")
        expanded += length
        if out is None or tag in (SKIP, CRC):
            src.seek(start + stored)
            if out is not None:
                out.seek(length, 1)
            continue
        src.seek(start + chunk)
        fill = src.read(4) if tag == FILL else None
        while length:
            step = min(length, 1 << 20)
            data = fill * (step // 4) if fill is not None else src.read(step)
            if len(data) != step:
                raise ValueError("truncated sparse payload")
            out.write(data)
            length -= step
    if expanded != blocks * block or src.tell() != size:
        raise ValueError("inconsistent sparse block count or trailing data")
    if out is not None:
        out.truncate()
        out.seek(0)
    return expanded
