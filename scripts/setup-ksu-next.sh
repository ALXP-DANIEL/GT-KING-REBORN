#!/usr/bin/env bash
# Pin the B922 built-in driver. Never run a remote setup script.
set -euo pipefail
kernel="${TOP:?Set TOP to the Android checkout}/kernel/platform/kernel-5.15/vendor/amlogic/kernel"
revision=4c706b5938665866ebe16944a481a7b91e3396af
cd "$kernel"
[[ -f drivers/Makefile && -f drivers/Kconfig ]] || { echo "Missing kernel drivers. Run repo sync." >&2; exit 1; }
if [[ ! -e KernelSU-Next && ! -L KernelSU-Next ]]; then
    git clone --branch v3.4.2 --single-branch https://github.com/KernelSU-Next/KernelSU-Next.git KernelSU-Next
fi
if [[ -L KernelSU-Next || ! -d KernelSU-Next/.git ||
      "$(git -C KernelSU-Next rev-parse HEAD)" != "$revision" ]] ||
      ! git -C KernelSU-Next diff --quiet HEAD -- kernel; then
    echo "Expected unmodified KernelSU-Next v3.4.2 ($revision). Existing checkout preserved." >&2
    exit 1
fi
python3 - <<'PY'
from pathlib import Path
import tempfile

driver = Path("KernelSU-Next/kernel")
link = Path("drivers/kernelsu")
target = "../KernelSU-Next/kernel"
if not all((driver / name).is_file() for name in ("Kconfig", "Kbuild")):
    raise SystemExit("Incomplete KernelSU-Next source")
if link.is_symlink() and str(link.readlink()) != target or link.exists() and not link.is_symlink():
    raise SystemExit(f"Conflicting driver at {link}")
make, config = Path("drivers/Makefile"), Path("drivers/Kconfig")
if make.is_symlink() or config.is_symlink():
    raise SystemExit("Refusing redirected driver configuration")
updates = {}
for path, line in [(make, 'obj-$(CONFIG_KSU) += kernelsu/'),
                   (config, 'source "drivers/kernelsu/Kconfig"')]:
    text = path.read_text()
    entries = [s.strip() for s in text.splitlines() if 'kernelsu/' in s.lower()]
    if entries == [line]:
        continue
    if entries:
        raise SystemExit(f"Conflicting KernelSU entry in {path}")
    if path == config:
        before, marker, tail = text.rpartition("\nendmenu")
        if not marker or tail.strip():
            raise SystemExit("Unexpected drivers/Kconfig layout")
        updates[path] = before + "\n" + line + marker + tail
    else:
        updates[path] = text.rstrip() + "\n\n" + line + "\n"

# Older setup runs could create a dangling nested link that breaks Bazel globs.
nested = driver / "kernel"
if nested.is_symlink() and str(nested.readlink()) == target and not nested.exists():
    backup = Path(tempfile.mkdtemp(dir="KernelSU-Next/.git", prefix="b922-link-"))
    nested.rename(backup / "kernel")
    print("Preserved stale link under", backup)
if not link.is_symlink():
    link.symlink_to(target)
for path, text in updates.items():
    path.write_text(text)
PY
echo "B922 KernelSU-Next v3.4.2 ready."
