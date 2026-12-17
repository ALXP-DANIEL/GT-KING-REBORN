#!/usr/bin/env bash
set -euo pipefail

TOP="${TOP:-$HOME/android/lineage-24.0}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PATCH_DIR="$(cd "$SCRIPT_DIR/.." && pwd)/patches/spoofing-hub"

apply_repo() {
  local rel="$1"
  local pdir="$PATCH_DIR/$2"
  local target="$TOP/$rel"
  echo "=== Applying Spoofing Hub patches to $rel ==="
  local recent
  recent=$(git -C "$target" log --format=%s -n 25)
  for p in "$pdir"/*.patch; do
    [ -e "$p" ] || continue
    local subj
    subj=$(git mailinfo /dev/null /dev/null < "$p" | sed -n "s/^Subject: //p")
    if printf "%s\n" "$recent" | grep -Fxq "$subj"; then
      echo "  [skip] already applied: $subj"
      continue
    fi
    echo "  [am]   $subj"
    git -C "$target" am --3way "$p"
  done
}

apply_repo "system/security"          "system_security"
apply_repo "device/lineage/sepolicy"  "device_lineage_sepolicy"
apply_repo "bionic"                   "bionic"
apply_repo "frameworks/base"          "frameworks_base"
apply_repo "packages/apps/TvSettings" "packages_apps_TvSettings"

echo "Done! All Spoofing Hub patches applied to $TOP."
