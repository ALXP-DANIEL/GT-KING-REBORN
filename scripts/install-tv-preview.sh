#!/usr/bin/env bash
# Install only the read-only B922 information page, without creating commits.
set -euo pipefail
tv="${1:?Expected LineageOS checkout}/packages/apps/TvSettings"
patch="$(cd "$(dirname "$0")/.." && pwd)/patches/tv-settings/b922-hub.patch"
if [[ ! -f "$tv/Settings/res/xml/device.xml" || -e "$tv/Settings/res/xml/spoofing_hub.xml" ]]; then
    echo "Expected synced LineageOS TvSettings without the legacy Hub series." >&2
    exit 1
fi
if git -C "$tv" apply --reverse --check "$patch" 2>/dev/null; then
    exit 0
fi
git -C "$tv" apply --check "$patch"
git -C "$tv" apply "$patch"
