# Beelink GT-King (`B922` / `P0`) — LineageOS 24.0 (Android 17 TV, kernel 5.15)

Complete bring-up scaffold for **LineageOS 24.0 (Android 17 TV)** on the **Beelink GT-King `B922` (`P0` DDR4)** hardware revision using `LineageOS/android_device_amlogic_g12-common` and Amlogic **kernel-5.15** (modeled on `radxa02pro` G12B).

## Verified `B922` hardware vs `reference/` (`SA9X`/`SB9X`/`C92X`)

| Component | `reference/` (`SA9X`/`SB9X`/`C92X`) | This target (`B922` / `P0`) |
|---|---|---|
| RAM / BL2 | 4 GB LPDDR4 (2022-04-01 BL) | **4 GB DDR4** (`U-Boot 2015.01-gf63c083`, Oct 28 2020, BL2 `g12b_v1.1.3389-92241b5`) |
| SoC revision | S922X Rev B (`g12b_w400_b`, 2.2 GHz A73) | **Rev A + Rev B** multi-DTB (`g12b_w400_a`: A73 1.7 GHz / A53 1.8 GHz; `g12b_w400_b`: A73 2.2 GHz / A53 1.8 GHz) |
| Wi-Fi / BT | AP6275S (`BCM43752A2` + `BCM4362A2`) | **AP6356S** (`BCM4356A2` + `BCM43569A2`) / **AP6398S** (`BCM4359C0`), extracted from `B922` `P0` vendor |
| Ethernet PHY | RTL8211F (`mc_val=0x1629`, `rx_delay=1`) | Rev A: `mc_val=0x1621`, `cali_val=0x10000`, `rx_delay=0`; Rev B: `mc_val=0x1629`, `cali_val=0x60000`, `rx_delay=1` |
| Audio | HDMI / S-PDIF / analog (`i2s2hdmi = <1>`) | Same `i2s2hdmi = <1>` fix applied on `aml_tdmb` in kernel-5.15 DTS |
| Kernel | Linux 4.9 (Android 15) | **Amlogic kernel-5.15** (Android 17 / `lineage-24.0`, Kleaf Bazel) |

## Repository layout

- `device/beelink/galilei_b922/` — LineageOS 24.0 device tree (`BoardConfig.mk`, `device.mk`, `lineage_galilei_b922.mk`, `vendor.prop`, `extract-files.py`, `build/tasks/factory.mk`, `bluetooth/`, `remote/`, `keylayout/`, `factory/`, extracted `firmware/` blobs, and optional `googletv/` overlay)
- `kernel/beelink/galilei_b922-build/` — Kleaf Bazel build config for `kernel-5.15` (`BUILD.bazel`, `build.config.galilei_b922`, `modules.bzl`) + `dts/g12b_s922x_galilei_b922_{common.dtsi,a.dts,b.dts}`
- `local_manifests/galilei_b922.xml` — Repo local manifest for `lineage-24.0` Amlogic G12 + `kernel-5.15` repos
- `scripts/`
  - `build-b922.sh` — Setup, bootloader patching, build, and multi-DTB helper
  - `patch-b922-bl33-env.py` + `hook.py` — Injects the 130-byte `bl33` chain-load hook into the 147-byte default `preboot=` of `B922` `bootloader.PARTITION` (verified 17 bytes slack)
  - `make-b922-multidtb.py` — Packs Rev A (`g12b_w400_a`) + Rev B (`g12b_w400_b`) DTBs into an Amlogic `AML_` multi-DTB v2 image
- `firmware/unpacked_img/` — Extracted `B922` `P0` stock partitions (`bootloader.PARTITION`, `_aml_dtb.PARTITION`, `vendor.PARTITION`, etc.)
- `reference/` — Cloned `MKmajster/gt-king-android-tv` for reference

## End-to-end build workflow (Linux build host)

### 1. Sync LineageOS 24.0 + Amlogic kernel-5.15
```bash
mkdir -p ~/android/lineage24 && cd ~/android/lineage24
repo init -u https://github.com/LineageOS/android.git -b lineage-24.0 --git-lfs
TOP=~/android/lineage24 bash /path/to/gt-king/scripts/build-b922.sh setup
repo sync -c -j$(nproc) --force-sync --no-clone-bundle --no-tags
# Re-run setup after sync so the B922 5.15 DTS files are copied into common_drivers
TOP=~/android/lineage24 bash /path/to/gt-king/scripts/build-b922.sh setup
```

### 2. Patch the `B922` DDR4 bootloader (keeps B922 DDR4 BL2 intact)
```bash
TOP=~/android/lineage24 bash /path/to/gt-king/scripts/build-b922.sh patch-bl
```
Also build/place the second-stage LineageOS u-boot (`bl33.img`) and `misc.img` in `vendor/beelink/galilei_b922/radio/`, and run `extract-files.py` for the G12B Mali-G52 userspace blobs.

### 3. Build LineageOS 24.0 ATV
- **Plain ATV (recommended for first boot / hardware bring-up):**
  ```bash
  TOP=~/android/lineage24 bash /path/to/gt-king/scripts/build-b922.sh build
  ```
- **With Google TV baked in (`MindTheGapps 17.0 ATV` + `GoogleTVHome` + `Backdrop`):**
  1. Place MindTheGapps 17.0 ATV at `$TOP/vendor/mindthegapps/`.
  2. Drop `GoogleTVHome.apk` (`com.google.android.apps.tv.launcherx`) and `Backdrop.apk` (`com.google.android.backdrop`) into `device/beelink/galilei_b922/googletv/prebuilt/` and uncomment their blocks in `device/beelink/galilei_b922/googletv/Android.bp`.
  3. Build with `WITH_GOOGLETV=true`:
     ```bash
     TOP=~/android/lineage24 WITH_GOOGLETV=true bash /path/to/gt-king/scripts/build-b922.sh build
     ```
- **Pack Rev A + Rev B multi-DTB:**
  ```bash
  TOP=~/android/lineage24 bash /path/to/gt-king/scripts/build-b922.sh multidtb
  ```

## Safe flashing & preserving Widevine L1 keys

> **WARNING:** On Beelink GT-King `B922` units, using Amlogic USB Burning Tool's **Erase all / Force erase all** can permanently wipe factory DRM keys in `rsv` / `tee` (`unifykey`), dropping Widevine from **L1 to L3** permanently.

1. **Back up your box first** (over ADB root or TWRP/CoreELEC before touching USB Burning Tool):
   - Dump `/dev/block/rsv`, `/dev/block/tee`, `/dev/block/cri_data`, and `/dev/block/bootloader`.
2. **Test the patched bootloader on microSD first** (`sd-hook-test.img` output from `patch-b922-bl33-env.py`) — Amlogic BootROM tries SD before eMMC, so you can verify DDR4 boot without touching eMMC.
3. **Flash via Amlogic USB Burning Tool 2.2.0** (USB-A ↔ USB-A cable on the USB 2.0 OTG port next to the microSD slot):
   - Use **Normal erase** (not *Force erase all*) and leave **Erase bootloader** unticked unless intentionally writing the patched `B922` bootloader.
   - Enter burn mode from Android via `adb reboot update`.
