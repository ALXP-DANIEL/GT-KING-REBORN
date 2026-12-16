#!/usr/bin/env bash
# Fetch & extract pure Google TV ("Amati") prebuilt APKs, tvsystem framework jar,
# Settings RRO overlays, and Amati XMLs from the latest MindTheGapps 17.0.0 arm64 ATV-gtv release.
#
# Usage:
#   bash scripts/fetch-googletv.sh
#   CACHE_DIR=/path/to/cache bash scripts/fetch-googletv.sh
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GTV="$ROOT/device/beelink/galilei_b922/googletv"
CACHE_DIR="${CACHE_DIR:-$ROOT/.cache/googletv}"

if [ -f "$GTV/prebuilt/TVLauncherXPrebuilt.apk" ] && \
   [ -f "$GTV/prebuilt/TVDreamXPrebuilt.apk" ] && \
   [ -f "$GTV/prebuilt/LatinIMEGoogleTvPrebuilt.apk" ] && \
   [ -f "$GTV/prebuilt/AtvAxel.apk" ] && \
   [ -f "$GTV/prebuilt/TvContextAgenticServices.apk" ] && \
   [ -f "$GTV/prebuilt/GooglePartnerSetup.apk" ] && \
   [ -f "$GTV/prebuilt/KidsGmsCorePrebuiltTv.apk" ] && \
   [ -f "$GTV/prebuilt/framework/com.android.libraries.tv.tvsystem.jar" ] && \
   [ -f "$GTV/prebuilt/overlay/TvSettingsGoogleResOverlay.apk" ] && \
   [ "${FORCE:-0}" != "1" ]; then
  echo "[googletv] All Google TV prebuilts already present in $GTV/prebuilt (set FORCE=1 to re-fetch)."
  exit 0
fi

mkdir -p "$CACHE_DIR" "$GTV/prebuilt/overlay" "$GTV/prebuilt/framework" \
         "$GTV/permissions" "$GTV/sysconfig" "$GTV/default-permissions"

echo "[googletv] Querying latest MindTheGapps/17.0.0-arm64-ATV release..."
read -r ZIP_NAME ZIP_URL SHA_URL < <(
  curl -fsSL "https://api.github.com/repos/MindTheGapps/17.0.0-arm64-ATV/releases" | python3 -c '
import sys, json
for rel in json.load(sys.stdin):
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
    zips = [n for n in assets if "-ATV-gtv-" in n and n.endswith(".zip")]
    if zips:
        z = zips[0]
        print(z, assets[z], assets.get(z + ".sha256sum", ""))
        sys.exit(0)
sys.exit("No -ATV-gtv- asset found in MindTheGapps/17.0.0-arm64-ATV releases")
'
)

ZIP_PATH="$CACHE_DIR/$ZIP_NAME"
SHA_PATH="$CACHE_DIR/$ZIP_NAME.sha256sum"

if [ ! -f "$ZIP_PATH" ]; then
  echo "[googletv] Downloading $ZIP_NAME..."
  curl -fL --progress-bar -o "$ZIP_PATH" "$ZIP_URL"
fi

if [ -n "$SHA_URL" ]; then
  curl -fsSL -o "$SHA_PATH" "$SHA_URL"
  echo "[googletv] Verifying SHA-256..."
  (cd "$CACHE_DIR" && (sha256sum -c "$ZIP_NAME.sha256sum" 2>/dev/null || shasum -a 256 -c "$ZIP_NAME.sha256sum"))
fi

echo "[googletv] Extracting Google TV apps, tvsystem framework, RRO overlays, and Amati XMLs..."
unzip -qo -j "$ZIP_PATH" \
  system/product/priv-app/TVLauncherXPrebuilt/TVLauncherXPrebuilt.apk \
  system/product/priv-app/TVDreamXPrebuilt/TVDreamXPrebuilt.apk \
  system/product/priv-app/AtvAxel/AtvAxel.apk \
  system/product/priv-app/TvContextAgenticServices/TvContextAgenticServices.apk \
  system/product/priv-app/PrebuiltGmsCorePano/m/independent/KidsGmsCorePrebuiltTv.apk \
  system/product/app/LatinIMEGoogleTvPrebuilt/LatinIMEGoogleTvPrebuilt.apk \
  system/system_ext/priv-app/GooglePartnerSetup/GooglePartnerSetup.apk \
  -d "$GTV/prebuilt"

unzip -qo -j "$ZIP_PATH" \
  system/system_ext/framework/com.android.libraries.tv.tvsystem.jar \
  -d "$GTV/prebuilt/framework"

unzip -qo -j "$ZIP_PATH" \
  system/product/overlay/ConnectivityOverlayTV.apk \
  system/product/overlay/GTVSConfigOverlayX.apk \
  system/product/overlay/GTVSSettingsProviderOverlayX.apk \
  system/product/overlay/TvSettingsFeatureStringsOverlay.apk \
  system/product/overlay/TvSettingsGmsResOverlay.apk \
  system/product/overlay/TvSettingsGoogleResOverlay.apk \
  system/product/overlay/TvSettingsVendorResOverlay.apk \
  -d "$GTV/prebuilt/overlay"

unzip -qo -j "$ZIP_PATH" \
  system/product/etc/permissions/privapp-permissions-atv-amati-product.xml \
  system/system_ext/etc/permissions/com.android.libraries.tv.tvsystem.xml \
  -d "$GTV/permissions"

unzip -qo -j "$ZIP_PATH" \
  system/product/etc/sysconfig/amati_experience.xml \
  -d "$GTV/sysconfig"

unzip -qo -j "$ZIP_PATH" \
  system/product/etc/default-permissions/default-atv-amati-permissions.xml \
  -d "$GTV/default-permissions"

echo "[googletv] Done:"
ls -lh "$GTV/prebuilt/"*.apk "$GTV/prebuilt/framework/"*.jar "$GTV/prebuilt/overlay/"*.apk
