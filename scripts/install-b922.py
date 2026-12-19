#!/usr/bin/env python3
"""Install GT-King sources without deleting other files in a LineageOS tree."""
import filecmp
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEVICE = Path("device/beelink/galilei_b922")
KERNEL = Path("kernel/beelink/galilei_b922-build")
PLATFORM = Path("kernel/platform/kernel-5.15/vendor")
DTS = PLATFORM / "amlogic/common_drivers/arch/arm64/boot/dts/amlogic"
PREBUILT = DEVICE / "googletv/prebuilt"


def inputs():
    google = os.environ.get("WITH_GOOGLETV", "true")
    if google not in ("true", "false"):
        raise SystemExit("WITH_GOOGLETV must be true or false")
    for source, target in ((DEVICE, DEVICE), (KERNEL, PLATFORM / "beelink" / KERNEL.name)):
        for path in sorted((ROOT / source).rglob("*")):
            rel = path.relative_to(ROOT / source)
            if any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
                continue
            if google == "false" and ROOT / PREBUILT in path.parents:
                continue
            if path.is_file():
                yield path, target / rel
    if google == "true":
        yield ROOT / PREBUILT / ".source-sha256", PREBUILT / ".source-sha256"
    for helper in ("make-b922-multidtb.py", "prepare-radio.py", "patch-b922-bl33-env.py", "hook.py", "b922_sparse.py"):
        yield ROOT / "scripts" / helper, DEVICE / "build" / helper
    for path in sorted((ROOT / KERNEL / "dts").glob("*.dts*")):
        yield path, DTS / path.name


def install(top):
    top = top.resolve()
    if top == ROOT or not (top / ".repo").is_dir() or not (top / DTS).is_dir():
        raise SystemExit("Expected a separate synced LineageOS checkout")
    payload = top / PREBUILT
    if payload.resolve() != payload:
        raise SystemExit(f"Refusing to prune a redirected Google TV directory: {payload}")
    files = dict((rel, src) for src, rel in inputs())
    for rel, src in files.items():
        dest = top / rel
        if not src.is_file() or src.is_symlink():
            raise SystemExit(f"Missing or unsupported input: {src}")
        if dest.resolve() != dest or dest.is_symlink() or (dest.exists() and not dest.is_file()):
            raise SystemExit(f"Refusing to overwrite a symlink or directory: {dest}")

    # Stage changed files first. The temporary directory is inside .repo so Android
    # never sees duplicate build files. Only generated APK payloads are pruned.
    previous = None
    with tempfile.TemporaryDirectory(prefix="b922-stage-", dir=top / ".repo") as tmp:
        stage = Path(tmp)
        changed = []
        for rel, src in files.items():
            dest = top / rel
            if (dest.exists() and dest.stat().st_mode == src.stat().st_mode
                    and filecmp.cmp(src, dest, shallow=False)):
                continue
            (stage / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, stage / rel)
            changed.append(rel)
        stale = [p.relative_to(top) for p in (top / PREBUILT).rglob("*")
                 if p.is_file() and p.relative_to(top) not in files]
        for rel in changed + stale:
            dest = top / rel
            if dest.exists():
                if previous is None:
                    previous = Path(tempfile.mkdtemp(prefix="b922-backup-", dir=top / ".repo"))
                    print(f"Previous files saved under {previous}", flush=True)
                backup = previous / rel
                backup.parent.mkdir(parents=True, exist_ok=True)
                if rel in stale:
                    dest.rename(backup)
                    continue
                shutil.copy2(dest, backup)
            dest.parent.mkdir(parents=True, exist_ok=True)
            (stage / rel).replace(dest)
        print(f"Installed {len(changed)} changed files, retired {len(stale)} generated files")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: install-b922.py LINEAGE_TOP")
    install(Path(sys.argv[1]))
