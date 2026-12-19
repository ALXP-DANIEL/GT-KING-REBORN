# Beelink GT-King (`B922` / `P0`) — LineageOS 24.0 (Android 17 Google TV, kernel 5.15)

Bring-up for **LineageOS 24.0 (Android 17 Google TV)** on the **Beelink GT-King `B922` (`P0` DDR4)** hardware revision using `LineageOS/android_device_amlogic_g12-common`, Amlogic **kernel-5.15** (Kleaf Bazel), default **Google TV ("Amati")**, and the optional **Evolution X Spoofing Hub** (PIF + TrickyStore + broken-TEE software fallback).

## Hardware (`B922` / `P0`)

| Component | Specification |
|---|---|
| SoC | Amlogic **S922X** (`g12b`), Rev A (A73 1.7 GHz / A53 1.8 GHz) & Rev B (A73 2.2 GHz / A53 1.8 GHz) multi-DTB |
| RAM / BL2 | **4 GB DDR4** (`U-Boot 2015.01-gf63c083`, Oct 28 2020, BL2 `g12b_v1.1.3389-92241b5`) |
| Wi-Fi / BT | **AP6356S** (`BCM4356A2` + `BCM43569A2`) / **AP6398S** (`BCM4359C0`), blobs included from `B922` `P0` stock |
| Ethernet PHY | RTL8211F RGMII — Rev A (`mc_val=0x1621`, `rx_delay=0`) & Rev B (`mc_val=0x1629`, `rx_delay=1`) |
| Audio | HDMI / S-PDIF / 3.5 mm L-PCM (`i2s2hdmi = <1>` on `aml_tdmb`) |
| GPU / Kernel | Mali-G52 Bifrost (`r47p0`) on **Amlogic kernel-5.15** |
| DRM | Widevine (stock `B922` OP-TEE + `g12-common` DRM shims, security level unverified) + ClearKey (`B922_WITH_TEE ?= true`) |
| Integrity | Optional **Spoofing Hub** (Evolution X PIF + TrickyStore + broken-TEE `keystore2` software fallback + TV Settings UI) |

### Identifying a B922

Use the serial prefix to identify the GT-King family. [CoreELEC lists two
4 GB GT-King device trees](https://coreelec.org/legacy/dtb/). The local
SlimboxTV P0 9.21 image includes both `g12b_w400_a` and `g12b_w400_b`.
Keep both in the package and let U-Boot select by chip revision. On a running
stock box, read the selected ID with `adb shell cat /proc/device-tree/amlogic-dt-id`.
The installed radio module and DRM provisioning still need device evidence.
The [MKmajster reference](https://github.com/MKmajster/gt-king-android-tv)
describes an AP6275S board, so its wireless configuration is a poor match
for the P0 firmware inventory.

## Architecture

The inherited Amlogic configuration builds an ARM64 kernel and 32-bit Android
userspace (armeabi-v7a). Use the **arm** Google TV package. For offline setup,
set `MTG_ZIP` to its absolute path with the adjacent `.sha256sum` file.
ARM64-only apps require a separate userspace port. The current Mali blob,
TEE client and DRM shims are 32-bit. The Widevine security level requires
on-device verification.

### Checking candidate vendor files

Run `python3 scripts/audit-vendor-abi.py PATH` on an extracted vendor directory
or a raw or Android sparse ext4 vendor image (image input requires Python
`ext4`). The local SlimboxTV B922 P0 image contains 219 ARM32 userspace ELF
files and no ARM64 userspace ELF files. This inventory does not test runtime
compatibility. The included `tee/lib/libamavutils.so` comes from that image's
`/lib/libamavutils.so` and provides four TVP functions imported by libsecmem.

The four ARM32 TEE executables and libraries have no undefined mangled C++
symbols. The loader still needs all declared libraries, including libbinder
and libui. The OEMCrypto prebuilt retains the original liboemcrypto.so SONAME
under a renamed file so the common shim can own the public filename. Only
this module skips the ELF check. The [LineageOS G12 DRM definitions](https://github.com/LineageOS/android_device_amlogic_g12-common/blob/lineage-24.0/compat/drm/Android.bp)
mark the OEMCrypto vendor stub non-installable. The local ARM32 libsecmem
lists libsecmem_shim.so in DT_NEEDED. Verify loading and secure playback on the box.

## TV Settings integration

Setup leaves the five Android repositories used by the optional patch series
untouched. The standalone patch helper uses `git am`, creating local commits
and potentially leaving a partially applied series on conflict. Existing
patches remain in place when setup is repeated. Use a clean checkout for an
unmodified LineageOS security baseline.

The [source comparison and safety review](patches/spoofing-hub/REVIEW.md)
covers the partial Evolution X port, its local TV controls and remaining
verification. No hardware-backed attestation or DRM level has been verified.

## Layout

- `device/beelink/galilei_b922/` — LineageOS 24.0 device tree (`BoardConfig.mk`, `device.mk`, `lineage_galilei_b922.mk`, `vendor.prop`, `extract-files.py`, `build/tasks/factory.mk`, `bluetooth/`, `remote/`, `keylayout/`, `factory/`, `firmware/`, `googletv/`)
- `kernel/beelink/galilei_b922-build/` — Kleaf Bazel build config for `kernel-5.15` (`BUILD.bazel`, `build.config.galilei_b922`, `modules.bzl`) + `dts/g12b_s922x_galilei_b922_{common.dtsi,a.dts,b.dts}`
- `local_manifests/galilei_b922.xml` — Repo local manifest for `lineage-24.0` Amlogic G12 + `kernel-5.15` repos
- `patches/spoofing-hub/` — Evolution X Spoofing Hub patches (`keystore2`, `bionic`, `frameworks/base`, `sepolicy`, `TvSettings`)
- `scripts/`
  - `apply-spoofing-hub.sh` — Applies the local patch series and skips matching subjects in the last 25 commits
  - `build-b922.sh` — Setup, bootloader patching, build, and multi-DTB helper
  - `fetch-googletv.sh` — Auto-fetches, SHA-256 verifies, and bakes the entire `MindTheGapps-17.0.0-arm-ATV-gtv` zip (Google TV Home `TVLauncherX`, Ambient Mode `TVDreamX`, Gboard TV, Play Store, GmsCore, Assistant, Setup Wizard, `tvsystem.jar`, Amati XMLs, and all 7 Google TV Settings RRO overlays)
  - `patch-adservices-visibility.py` — Adds a package-scoped Soong visibility exception for the B922 Google TV prebuilt without changing other AdServices visibility entries
  - `patch-b922-bl33-env.py` + `hook.py` — Patches the 130-byte `bl33` chain-load hook into the 147-byte default `preboot=` of `B922` `bootloader.PARTITION` (17 bytes slack)
  - `make-b922-multidtb.py` — Packs Rev A (`g12b_w400_a`) + Rev B (`g12b_w400_b`) DTBs into an Amlogic `AML_` multi-DTB v2 image

## Building (Linux build host)

### 1. Sync LineageOS 24.0 + Amlogic kernel-5.15
```bash
mkdir -p ~/android/lineage-24.0 && cd ~/android/lineage-24.0
repo init -u https://github.com/LineageOS/android.git -b lineage-24.0 --depth=1 --git-lfs
TOP=~/android/lineage-24.0 bash /path/to/GT-KING-REBORN/scripts/build-b922.sh setup
repo sync -c -j$(nproc) --no-clone-bundle --no-tags
# Re-run setup after sync to install the board files and Google TV packages.
TOP=~/android/lineage-24.0 bash /path/to/GT-KING-REBORN/scripts/build-b922.sh setup
```

### Bring-up options

Both features default to enabled. To isolate startup problems, export either
option in the build shell before setup and keep it set through the build.

```bash
export WITH_GOOGLETV=false
export B922_WITH_TEE=false
```

Plain ATV setup skips the download and backs up previously installed Google TV
files. Unset the variable and repeat setup to restore Google TV. Disabling the
stock TEE packages selects the [G12 no-AVB fstab](https://github.com/LineageOS/android_device_amlogic_g12-common/blob/lineage-24.0/init/Android.bp)
and the common Keymaster service. Use that setting only for isolated debugging.
TEE selection alone cannot establish verified boot. The inherited
[Amlogic board configuration](https://github.com/LineageOS/android_device_amlogic_common/blob/lineage-24.0/BoardConfigAmlogic.mk)
passes vbmeta flags 3 unless `WITH_AVB=true` and defaults to a public test
key when no custom key is supplied. Verify signing and the bootloader trust
chain separately before considering a release.
Neither setting guarantees a particular Widevine level.

### Home and first boot

The ARM API 37 package replaces Catapult and the fallback TV launchers with
Google TV Home. Plain ATV retains Catapult. The generator checks the archive
metadata and stops if a new release requests unreviewed package replacements.
LineageSetupWizard stays installed because its
[Leanback startup path](https://github.com/LineageOS/android_packages_apps_SetupWizard/blob/lineage-24.0/app/src/main/java/org/lineageos/setupwizard/SetupWizardActivity.kt)
exits when Google services are present. After first-run setup, verify that
Home opens LauncherX without a resolver and that the remote can return from
Ambient Mode. Repeat setup to regenerate older package declarations.

### Updating an existing checkout

Setup preserves unrelated device and kernel files. It backs up replaced files
and retired Google TV payloads under `.repo/b922-backup-*` and prints the
directory. Setup backs up changed local manifests before atomic replacement
and leaves identical manifests untouched. The Google TV installer also saves a previous unmanaged
`prebuilt/` directory under `.cache/previous-gtv-*` on first replacement.

Interrupted Google TV downloads resume from `.zip.part` when supported.
The installer verifies SHA-256 before replacing the cached ZIP and checks
native APK architectures before replacing the generated files. It reads
required and optional shared libraries from each manifest with `aapt2`
and preserves their order in Android.bp and Android.mk. Setup looks for the
synced SDK tool or an executable on PATH. Set `AAPT2` to an explicit SDK
build-tools executable for standalone or offline generation. A failed
verification leaves the previous installation in place. Use `FORCE=1` to
refresh a cached release or `MTG_ZIP` for an offline build.

When Google TV is enabled, setup and the build helper also apply an idempotent,
package-scoped visibility entry to the synced
`packages/modules/AdServices/adservices/framework/Android.bp` for
`TVDreamXPrebuilt`. Existing AdServices visibility entries are preserved.
Repeat setup after `repo sync`; the build helper also checks and reapplies the
change immediately before invoking the Android build.

### Host checks

Run `python3 -m unittest discover -s tests -v` from GT-KING-REBORN. After sync,
run `TOP=~/android/lineage-24.0 bash scripts/check-b922-dts.sh` with the
device-tree-compiler package and a C preprocessor installed. The script compiles
both revisions and checks the Ethernet PHY, calibration, partition links, RTC,
wireless GPIOs, SDIO width and HDMI audio routing. It then validates a temporary
multi-DTB. It accepts `CPP`, `DTC`, and
`FDTGET` overrides. The RTL8211F address and reset wiring follow the
[upstream W400 board](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/amlogic/meson-g12b-w400.dtsi).
Link detection uses polling and still needs a physical Ethernet test.

### 2. Prepare vendor inputs

After setup, use a Linux build host with a current Python 3 on PATH.
Lineage extract-utils uses pattern matching, which requires Python 3.10 or newer.

```bash
TOP=~/android/lineage-24.0 bash scripts/build-b922.sh graphics
```

This fetches only the two ARM32 libraries from a
[pinned G12B vendor revision](https://github.com/TheMuppets/proprietary_vendor_radxa_radxa02pro/tree/121cb4fd14314ee9e9dde242579e51c3ef8f4c2d/proprietary/vendor/lib).
The r32p1 Mali driver matches the original B922 extraction hash. The helper
checks SHA-256 before and after running Lineage extract-utils with
`--no-cleanup`. No other board's radio images are imported. For offline use,
run `python3 scripts/fetch-b922-graphics.py` on a connected machine and copy
the printed directory to the build host. Set `GRAPHICS_SOURCE` to that
directory containing `vendor/lib/` when running the graphics command.

The manifest supplies the common vendor tree. Regenerate any older device vendor makefiles that
register bootloader, BL33 or misc as radio files. The
[G12 OTA script](https://github.com/LineageOS/android_device_amlogic_g12-common/blob/lineage-24.0/releasetools/releasetools.py)
writes the bootloader if it finds `RADIO/bootloader.img`. Verify that entry
is absent from target files before testing an OTA.

### Optional factory preparation

Skip to step 3 for ROM bring-up. Prepare factory inputs **after** extraction,
which can replace the device vendor directory.

```bash
python3 scripts/patch-b922-bl33-env.py --check /path/to/b922-bootloader.PARTITION
TOP=~/android/lineage-24.0 BL_IN=/path/to/b922-bootloader.PARTITION \
  bash /path/to/GT-KING-REBORN/scripts/build-b922.sh patch-bl
```

Both `--check` and `patch-bl` require the first 64 KiB of the unprefixed
image to match the reviewed SlimboxTV GT-King P0 9.21 DDR stage. Other
firmware revisions need separate review. This fingerprint identifies the
reference bytes only. It cannot confirm which firmware is on your box.
The patcher and factory hook checker select BL33 by FIP UUID and reject
duplicate or overlapping BL33 entries. The factory hook check alone does
not compare the DDR-stage fingerprint.

The [LineageOS 24.0 U-Boot build repository](https://github.com/LineageOS/android_hardware_amlogic_u-boot_build/tree/lineage-24.0)
supplies the G12B packaging utility. The default tool path uses the copy in
`fip-radxa-zero2`. Only the host tool is used. The first stage must come from
the B922. The local generator creates a B922 target in a temporary
copy of the synced LineageOS U-Boot tree. It checks the reviewed W400 inputs,
keeps both chip-revision DTB IDs and retains upstream recovery and boot verification.
BL33 runs compiled startup commands and reserves the shared `preboot` and
`bootcmd` during `defenv_reserv`. Its eMMC save guard requires the complete
`scripts/hook.py` command, allowing trailing spaces for the stock field.
A missing or modified hook blocks the entire environment save. This check
does not repair or authenticate an existing environment.

On Linux, put `aarch64-none-elf-gcc` and `arm-none-eabi-gcc` on PATH.
The B922 build uses Arm GNU Toolchain 13.2.Rel1 with the LineageOS U-Boot
snapshot at `4c5ffddfa30cc04b4f87441462b07c497b384e7a`. The generator applies
`b922-gcc.patch` to a disposable copy. It separates executable and writable
ELF segments and keeps compiler errors enabled. The raw image omits the crash
symbol map, its dependent timing profiler, verbose command help and the PLL
test command to fit the stock 0x140000-byte read. The loader still reads a
fixed length, so never truncate an oversized output.
The first command only tests target generation and Kconfig. The second builds
the raw second stage and checks ELF entry, architecture, size and board markers
before replacing `$TOP/out/b922-bl33/u-boot.bin`. No FIP or DDR firmware is built.

```bash
export TOP=~/android/lineage-24.0
bash scripts/build-b922.sh build-bl33 --prepare-only
bash scripts/build-b922.sh build-bl33
```

Treat the output as experimental until verified on B922 hardware with UART
and removable media. Check both boot stages, recovery, HDMI and hook persistence
across a cold boot before considering eMMC deployment.

Both factory targets check the unprefixed first-stage image for a bounded
FIP entry, matching BL33 payload SHA-256 and the exact decompressed hook.
To check that file separately, use
`python3 scripts/patch-b922-bl33-env.py --check-hook /path/to/bootloader.img`.
This checks the embedded default, not the saved environment on the device.
The digest is an integrity check and does not authenticate the firmware.

With the raw second-stage binary available, prepare the local factory inputs offline.

```bash
BL33_IN="$TOP/out/b922-bl33/u-boot.bin" \
  bash /path/to/GT-KING-REBORN/scripts/build-b922.sh prepare-radio
```

This writes a 4 KiB-aligned `bl33.img` and an 8 MiB `misc.img` with a
`boot-recovery` command under `vendor/beelink/galilei_b922/radio/`.
Existing files are preserved. Factory installation accepts only the generated
recovery message with zero padding. A misc dump with wipe arguments, a stale
status or other data fails validation. The upgrade package excludes misc.
Re-run setup to install both factory validation scripts before rebuilding.
Format checks cannot establish the correct board,
entry point or boot behavior.

### 3. Build

Both build modes verify the installed graphics blobs and generated module names.
They reject legacy vendor makefiles that still add factory firmware to OTAs.
These checks run in the wrapper. For direct Make builds, run
`python3 scripts/fetch-b922-graphics.py --installed "$TOP/vendor/beelink/galilei_b922"` first.

With incomplete factory inputs the helper runs only `mka bacon`. A ROM ZIP
assumes a compatible partition layout and boot chain already exist. With all
three inputs staged, the helper checks them and builds both factory images too.
Use `factory` in place of `build` to require them and fail early if missing.

- **Build ROM (Google TV enabled by default):**
  ```bash
  TOP=~/android/lineage-24.0 bash /path/to/GT-KING-REBORN/scripts/build-b922.sh build
  ```
- **Optional standalone Rev A + Rev B multi-DTB export. Both factory targets validate and reuse the Kleaf multi-DTB, including gzip-compressed images. Run setup again after updating the packer.**
  ```bash
  TOP=~/android/lineage-24.0 bash /path/to/GT-KING-REBORN/scripts/build-b922.sh multidtb
  ```

### Check a matching OTA and target-files pair

Run `python3 scripts/check-b922-release.py TARGET_FILES.zip OTA.zip` on the
final pair before testing. The check expects a B922 non-A/B update with the
B922 updater script. Re-run setup before generating target files. The B922
extension reads the target archive for incremental updates, rejects factory
radio inputs, and aborts on image extraction or DTB write failures. It rejects factory radio files and checks for references
to sensitive partitions. It compares DTB, DTBO and vbmeta bytes and validates
both embedded DTB revisions. The factory packer and release check both reject
incorrect partition names, sizes and ordering in either revision, including
gzip-compressed multi-DTB images. This structural check cannot authenticate the
signer or establish that the installed partition layout is compatible.

Use the source revision that produced the build. The checker compares vendor
and recovery module lists against this tree and checks that system_dlkm
loads zsmalloc and ZRAM. It also checks for the Mali driver and the files
requested by the packaged G12 media init script. File presence alone cannot
confirm kernel ABI compatibility or successful loads.

The checker reports AVB header flags and algorithm. Add `--strict-avb-header`
to reject unsigned vbmeta or disabled verification or hashtrees. Check actual
signatures against the intended release key with `avbtool verify_image` on
the complete image set. Header checks alone also accept test-key signatures.

### Image space

The bundled Google TV build uses EROFS for system, system_ext and product.
It omits the additional 552,000,000 bytes reserved by plain Lineage TV for
later add-ons. Plain ATV retains the upstream ext4 and reservation defaults.
Both configurations share the same 3 GiB dynamic partition group. Actual
fit depends on the built images. Factory validation checks sparse chunk
structure and expanded size without unpacking the full super image. It
does not verify content checksums or filesystem integrity.

### CPU placement and media checks

G12 imports the B922 target init file after its board defaults. On boot
completion the target assigns background, restricted and system-background
work to CPUs 0–1 (Cortex-A53). The shared defaults select CPUs 3 and 2–3,
which are Cortex-A73 cores on this board. Foreground and top-app scheduling
remain inherited. Verify the resulting masks in `/dev/cpuset/*/cpus` and
compare frame drops, launcher latency, thermal throttling and background
sync times under the same playback load. No performance gain is assumed.

Both DTBs are checked for the two CPU clusters, CPU and GPU cooling links,
critical trip types, the HDMI display graph, CEC active and sleep pin states,
and the stock 308 MiB reusable codec pool. These checks cannot verify sink
negotiation. Verify HDR10 and HLG using a compatible display, confirm actual
23.976/24/50/60 Hz transitions, and check audio formats at the receiver.
Test CEC wake after suspend with the TV both on and in standby.

### Memory baseline

The inherited G12 fstab requests ZRAM at 50% of visible RAM. Amlogic init
requests LZ4 and swappiness 150. The kernel loads zsmalloc and zram through
system_dlkm. Before changing LMKD or memory limits, check `/proc/swaps`,
`/sys/block/zram0/comp_algorithm`, `/proc/pressure/memory` and LMKD logs
during a long 4K stream and repeated launcher switches. Confirm that LZ4 is
selected after boot because module loading is asynchronous.

## Factory image limitations

**Experimental, unverified on hardware.** Both factory packages require the raw
second-stage `bl33.img` (at most 0x140000 bytes). Both stock DTBs place a 16 MiB
`rsv` after `boot`. The B922 layout preserves the stock partition sequence and
sizes through `tee`, then allocates 2 MiB each for `frp` and `bl33` before
3,076 MiB `super` (3 GiB dynamic group plus 4 MiB overhead).

The [Amlogic U-Boot partition code](https://github.com/LineageOS/android_hardware_amlogic_u-boot/blob/4c5ffddfa30cc04b4f87441462b07c497b384e7a/drivers/mmc/aml_emmc_partition.c)
merges `cache` into a fixed slot **before** `env`. Both revisions need the
stock 1,120 MiB cache. The inherited 800 MiB setting shifts later partitions
by 320 MiB. The reference non-A/B eMMC calculation gives these start offsets
in MiB for both revisions.

| Partition | Stock | B922 Reborn |
|---|---:|---:|
| cache | 108 | 108 |
| env | 1236 | 1236 |
| boot | 1372 | 1372 |
| rsv | 1396 | 1396 |
| tee | 1454 | 1454 |
| frp | absent | 1494 |
| bl33 | absent | 1504 |
| super | absent | 1514 |
| data | 4598 | 4598 |

The new partitions reuse the old vendor, odm, system and product region.
Discard earlier factory builds with the smaller cache, 6 MiB `rsv`, or
3,072 MiB `super`. These are source-derived offsets, not eMMC measurements.
The DTB checks verify declarations only. Confirm offsets against the physical
partition table and the bootloader's alignment rules. Do not assume an in-place upgrade
can preserve data. The upgrade configuration assumes a working chainloader is
already installed. It omits the bootloader partition and disables the SD burn
tool's bootloader erase request. The install configuration explicitly writes
the bootloader and misc partitions. Verify the actual eMMC layout and boot chain
before considering either image.

## Preserving factory data

> **WARNING:** On Beelink GT-King `B922` units, using Amlogic USB Burning Tool's **Force erase all** can permanently wipe factory DRM keys in `rsv` / `tee` (`unifykey`), dropping Widevine from **L1 to L3** permanently.

1. **Back up your box first** before flashing: dump `/dev/block/rsv`, `/dev/block/tee`, `/dev/block/cri_data`, and `/dev/block/bootloader`.
2. **Test the patched bootloader on microSD first** (`sd-hook-test.img` from `patch-b922-bl33-env.py`) — Amlogic BootROM tries SD before eMMC.
3. **Flash via Amlogic USB Burning Tool 2.2.0** (USB-A ↔ USB-A cable on the USB 2.0 OTG port next to the microSD slot): use **Normal erase** (not *Force erase all*), and enter burn mode via `adb reboot update`.

## Credits

- **LineageOS** & Amlogic `g12-common` / `radxa02pro` maintainers
- **MKmajster** (`MKmajster/gt-king-android-tv`) for GT-King IR tables, `i2s2hdmi` audio fix, and BL33 chain-load hook research
- **MindTheGapps** for Android 17 `ATV-gtv` packages
- **Evolution X** (and AxionOS / crDroid) for the Play Integrity Fix, TrickyStore, and `keystore2` broken-TEE fallback stack
