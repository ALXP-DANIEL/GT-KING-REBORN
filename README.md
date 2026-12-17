# Beelink GT-King (`B922` / `P0`) — LineageOS 24.0 (Android 17 Google TV, kernel 5.15)

Bring-up for **LineageOS 24.0 (Android 17 TV)** on the **Beelink GT-King `B922` (`P0` DDR4)** hardware revision using `LineageOS/android_device_amlogic_g12-common`, Amlogic **kernel-5.15** (Kleaf Bazel), and an optional one-command **pure Google TV ("Amati")** baker.

## Hardware (`B922` / `P0`)

| Component | Specification |
|---|---|
| SoC | Amlogic **S922X** (`g12b`), Rev A (A73 1.7 GHz / A53 1.8 GHz) & Rev B (A73 2.2 GHz / A53 1.8 GHz) multi-DTB |
| RAM / BL2 | **4 GB DDR4** (`U-Boot 2015.01-gf63c083`, Oct 28 2020, BL2 `g12b_v1.1.3389-92241b5`) |
| Wi-Fi / BT | **AP6356S** (`BCM4356A2` + `BCM43569A2`) / **AP6398S** (`BCM4359C0`), blobs included from `B922` `P0` stock |
| Ethernet PHY | RTL8211F RGMII — Rev A (`mc_val=0x1621`, `rx_delay=0`) & Rev B (`mc_val=0x1629`, `rx_delay=1`) |
| Audio | HDMI / S-PDIF / 3.5 mm L-PCM (`i2s2hdmi = <1>` on `aml_tdmb`) |
| GPU / Kernel | Mali-G52 Bifrost (`r47p0`) on **Amlogic kernel-5.15** |
| DRM | Widevine **L3** + ClearKey (`TARGET_HAS_TEE := false`) |
| Integrity | Built-in **Spoofing Hub** (Evolution X PIF + TrickyStore + broken-TEE `keystore2` software fallback + TV Settings UI) |

## Layout

- `device/beelink/galilei_b922/` — LineageOS 24.0 device tree (`BoardConfig.mk`, `device.mk`, `lineage_galilei_b922.mk`, `vendor.prop`, `extract-files.py`, `build/tasks/factory.mk`, `bluetooth/`, `remote/`, `keylayout/`, `factory/`, `firmware/`, `googletv/`)
- `kernel/beelink/galilei_b922-build/` — Kleaf Bazel build config for `kernel-5.15` (`BUILD.bazel`, `build.config.galilei_b922`, `modules.bzl`) + `dts/g12b_s922x_galilei_b922_{common.dtsi,a.dts,b.dts}`
- `local_manifests/galilei_b922.xml` — Repo local manifest for `lineage-24.0` Amlogic G12 + `kernel-5.15` repos
- `patches/spoofing-hub/` — Evolution X Spoofing Hub patches (`keystore2`, `bionic`, `frameworks/base`, `sepolicy`, `TvSettings`)
- `scripts/`
  - `apply-spoofing-hub.sh` — Idempotently applies all Spoofing Hub patches onto `lineage-24.0`
  - `build-b922.sh` — Setup, bootloader patching, build, and multi-DTB helper
  - `fetch-googletv.sh` — Auto-fetches, SHA-256 verifies, and bakes the entire `MindTheGapps-17.0.0-arm64-ATV-gtv` zip (Google TV Home `TVLauncherX`, Ambient Mode `TVDreamX`, Gboard TV, Play Store, GmsCore, Assistant, Setup Wizard, `tvsystem.jar`, Amati XMLs, and all 7 Google TV Settings RRO overlays)
  - `patch-b922-bl33-env.py` + `hook.py` — Patches the 130-byte `bl33` chain-load hook into the 147-byte default `preboot=` of `B922` `bootloader.PARTITION` (17 bytes slack)
  - `make-b922-multidtb.py` — Packs Rev A (`g12b_w400_a`) + Rev B (`g12b_w400_b`) DTBs into an Amlogic `AML_` multi-DTB v2 image

## Building (Linux build host)

### 1. Sync LineageOS 24.0 + Amlogic kernel-5.15
```bash
mkdir -p ~/android/lineage-24.0 && cd ~/android/lineage-24.0
repo init -u https://github.com/LineageOS/android.git -b lineage-24.0 --depth=1 --git-lfs
TOP=~/android/lineage-24.0 bash /path/to/GT-KING-REBORN/scripts/build-b922.sh setup
repo sync -c -j$(nproc) --force-sync --no-clone-bundle --no-tags
# Re-run setup after sync to copy the B922 Rev A/B 5.15 DTS files, fetch Google TV GApps,
# and apply the built-in Spoofing Hub patches
TOP=~/android/lineage-24.0 bash /path/to/GT-KING-REBORN/scripts/build-b922.sh setup
```

### 2. Patch the `B922` DDR4 bootloader
```bash
TOP=~/android/lineage-24.0 BL_IN=/path/to/b922-bootloader.PARTITION \
  bash /path/to/GT-KING-REBORN/scripts/build-b922.sh patch-bl
```
Also place the second-stage LineageOS u-boot (`bl33.img`) and `misc.img` in `vendor/beelink/galilei_b922/radio/`, and run `extract-files.py` for the G12B Mali-G52 userspace blobs.

### 3. Build
- **Pure Google TV (`WITH_GOOGLETV=true`):**
  ```bash
  TOP=~/android/lineage-24.0 WITH_GOOGLETV=true bash /path/to/GT-KING-REBORN/scripts/build-b922.sh build
  ```
- **Plain LineageOS ATV (no GApps, good for initial hardware bring-up):**
  ```bash
  TOP=~/android/lineage-24.0 bash /path/to/GT-KING-REBORN/scripts/build-b922.sh build
  ```
- **Pack Rev A + Rev B multi-DTB:**
  ```bash
  TOP=~/android/lineage-24.0 bash /path/to/GT-KING-REBORN/scripts/build-b922.sh multidtb
  ```

## Safe flashing & preserving factory Widevine L1 keys

> **WARNING:** On Beelink GT-King `B922` units, using Amlogic USB Burning Tool's **Force erase all** can permanently wipe factory DRM keys in `rsv` / `tee` (`unifykey`), dropping Widevine from **L1 to L3** permanently.

1. **Back up your box first** before flashing: dump `/dev/block/rsv`, `/dev/block/tee`, `/dev/block/cri_data`, and `/dev/block/bootloader`.
2. **Test the patched bootloader on microSD first** (`sd-hook-test.img` from `patch-b922-bl33-env.py`) — Amlogic BootROM tries SD before eMMC.
3. **Flash via Amlogic USB Burning Tool 2.2.0** (USB-A ↔ USB-A cable on the USB 2.0 OTG port next to the microSD slot): use **Normal erase** (not *Force erase all*), and enter burn mode via `adb reboot update`.

## Credits

- **LineageOS** & Amlogic `g12-common` / `radxa02pro` maintainers
- **MKmajster** (`MKmajster/gt-king-android-tv`) for GT-King IR tables, `i2s2hdmi` audio fix, and BL33 chain-load hook research
- **MindTheGapps** for Android 17 `ATV-gtv` packages
- **Evolution X** (and AxionOS / crDroid) for the Play Integrity Fix, TrickyStore, and `keystore2` broken-TEE fallback stack
