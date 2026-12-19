#!/usr/bin/env python3
"""Apply the B922-only Soong visibility exception required by Google TV."""

from pathlib import Path
import os
import re
import sys
import tempfile

PACKAGE = "//device/beelink/galilei_b922/googletv/prebuilt:__pkg__"
MODULE_HEADER = re.compile(
    r'(?m)^java_library\s*\{\s*\n[ \t]*name:\s*"android\.ext\.adservices",'
)


def patch_android_bp(path: Path) -> bool:
    """Add PACKAGE to android.ext.adservices visibility, preserving other entries."""
    if path.is_symlink() or not path.is_file():
        raise SystemExit(f"Expected a regular AdServices Android.bp file: {path}")

    source = path.read_text(encoding="utf-8")
    matches = list(MODULE_HEADER.finditer(source))
    if len(matches) != 1:
        raise SystemExit(
            f"Expected exactly one android.ext.adservices module in {path}; "
            f"found {len(matches)}"
        )

    header = matches[0]
    closing = re.search(r"(?m)^}", source[header.end():])
    if closing is None:
        raise SystemExit(f"Could not find the end of android.ext.adservices in {path}")

    block_start = header.start()
    block_end = header.end() + closing.start()
    module = source[block_start:block_end + 1]
    visibility = re.search(r"(?m)^([ \t]*)visibility:\s*\[\s*\n", module)
    if visibility is None:
        raise SystemExit(
            f"android.ext.adservices has no supported multiline visibility list in {path}"
        )

    list_end = module.find("]", visibility.end())
    if list_end < 0:
        raise SystemExit(f"Could not find the end of the visibility list in {path}")

    current_entries = module[visibility.end():list_end]
    if f'"{PACKAGE}"' in current_entries:
        print(f"[adservices] B922 package visibility already present in {path}")
        return False

    indent = visibility.group(1) + "    "
    insert_at = block_start + visibility.end()
    updated = (
        source[:insert_at]
        + f'{indent}"{PACKAGE}",\n'
        + source[insert_at:]
    )

    # Replace atomically and retain the source file's permissions.
    mode = path.stat().st_mode & 0o777
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=".Android.bp.b922-",
            delete=False,
        ) as temp:
            temp.write(updated)
            temp_path = Path(temp.name)
        os.chmod(temp_path, mode)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()

    print(f"[adservices] Added package-scoped B922 visibility to {path}")
    return True


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-adservices-visibility.py LINEAGE_TOP")
    top = Path(sys.argv[1]).resolve()
    android_bp = (
        top / "packages/modules/AdServices/adservices/framework/Android.bp"
    )
    patch_android_bp(android_bp)


if __name__ == "__main__":
    main()
