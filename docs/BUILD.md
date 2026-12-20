# Building B922 on Linux

Run commands from the GT-KING-REBORN root unless a command changes directories. Use a separate Android checkout.

## 1. Sync LineageOS 24.0 + Amlogic kernel-5.15
```bash
export TOP=~/android/lineage-24.0
mkdir -p "$TOP"
(cd "$TOP" && repo init -u https://github.com/LineageOS/android.git -b lineage-24.0 --depth=1 --git-lfs)
bash scripts/build-b922.sh setup
(cd "$TOP" && repo sync -c -j"$(nproc)" --no-clone-bundle --no-tags)
bash scripts/build-b922.sh setup
```

## KernelSU-Next

Setup and build verify [v3.4.2](https://github.com/KernelSU-Next/KernelSU-Next/tree/4c706b5938665866ebe16944a481a7b91e3396af)
in the Amlogic kernel checkout. The first run clones the pinned release if
missing. A different revision or modified tracked driver files stop setup
without a reset. The installer preserves a known dangling link from older
runs under the nested checkout’s Git directory.

Re-run setup after updating this repository. The kernel configuration check
requires `CONFIG_KSU=y`. The Android image does not bundle a manager APK.
Treat this as a root-capable personal build.

## Signing and verified boot

TEE selection alone cannot establish verified boot. The inherited
[Amlogic board configuration](https://github.com/LineageOS/android_device_amlogic_common/blob/lineage-24.0/BoardConfigAmlogic.mk)
passes vbmeta flags 3 unless `WITH_AVB=true` and defaults to a public test
key when no custom key is supplied. Verify signing and the bootloader trust
chain separately before considering a release.
Bundling Widevine does not guarantee a particular Widevine level.

## Home and first boot

The ARM API 37 package replaces Catapult and the fallback TV launchers with
Google TV Home. The generator checks the archive
metadata and stops if a new release requests unreviewed package replacements.
LineageSetupWizard stays installed because its
[Leanback startup path](https://github.com/LineageOS/android_packages_apps_SetupWizard/blob/lineage-24.0/app/src/main/java/org/lineageos/setupwizard/SetupWizardActivity.kt)
exits when Google services are present. After first-run setup, verify that
Home opens LauncherX without a resolver and that the remote can return from
Ambient Mode. Repeat setup to regenerate older package declarations.

## Updating an existing checkout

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

Setup and the build helper also apply an idempotent,
package-scoped visibility entry to the synced
`packages/modules/AdServices/adservices/framework/Android.bp` for
`TVDreamXPrebuilt`. Existing AdServices visibility entries are preserved.
Repeat setup after `repo sync`; the build helper also checks and reapplies the
change immediately before invoking the Android build.

## Host checks

Run `python3 -m unittest discover -s tests -v` from GT-KING-REBORN. After sync,
run `TOP=~/android/lineage-24.0 bash scripts/check-b922-dts.sh` with the
device-tree-compiler package and a C preprocessor installed. The script compiles
both revisions and checks the Ethernet PHY, calibration, partition links, RTC,
wireless GPIOs, SDIO width and HDMI audio routing. It then validates a temporary
multi-DTB. It accepts `CPP`, `DTC`, and
`FDTGET` overrides. The RTL8211F address and reset wiring follow the
[upstream W400 board](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/amlogic/meson-g12b-w400.dtsi).
Link detection uses polling and still needs a physical Ethernet test.

## 2. Prepare vendor inputs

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

## Prepare factory inputs

Prepare factory inputs **after** extraction,
which can replace the device vendor directory.

```bash
python3 scripts/patch-b922-bl33-env.py --check /path/to/b922-bootloader.PARTITION
TOP=~/android/lineage-24.0 BL_IN=/path/to/b922-bootloader.PARTITION \
  bash scripts/build-b922.sh patch-bl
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
  bash scripts/build-b922.sh prepare-radio
```

This writes a 4 KiB-aligned `bl33.img` and an 8 MiB `misc.img` with a
`boot-recovery` command under `vendor/beelink/galilei_b922/radio/`.
Existing files are preserved. Factory installation accepts only the generated
recovery message with zero padding. A misc dump with wipe arguments, a stale
status or other data fails validation. The upgrade package excludes misc.
Re-run setup to install both factory validation scripts before rebuilding.
Format checks cannot establish the correct board,
entry point or boot behavior.

## 3. Build

The wrapper verifies the installed graphics files and all three radio images,
checks the AdServices and TV Settings changes, then requests the ROM ZIP,
install package and upgrade package together. Incomplete firmware stops the
build before Android compilation. The OTA excludes the factory boot chain.

```bash
export TOP=~/android/lineage-24.0
bash scripts/build-b922.sh build
```

The `multidtb` utility exports both DTBs separately for inspection.
Factory packaging already validates and uses the Kleaf multi-DTB.

See [verification and factory limitations](HARDWARE.md).
