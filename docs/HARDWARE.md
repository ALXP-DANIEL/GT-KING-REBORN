# B922 hardware and verification

## Hardware (`B922` / `P0`)

| Component | Specification |
|---|---|
| SoC | Amlogic **S922X** (`g12b`), Rev A (A73 1.7 GHz / A53 1.8 GHz) & Rev B (A73 2.2 GHz / A53 1.8 GHz) multi-DTB |
| RAM / BL2 | **4 GB DDR4** (`U-Boot 2015.01-gf63c083`, Oct 28 2020, BL2 `g12b_v1.1.3389-92241b5`) |
| Wi-Fi / BT | **AP6356S** (`BCM4356A2` + `BCM43569A2`) / **AP6398S** (`BCM4359C0`), blobs included from `B922` `P0` stock |
| Ethernet PHY | RTL8211F RGMII — Rev A (`mc_val=0x1621`, `rx_delay=0`) & Rev B (`mc_val=0x1629`, `rx_delay=1`) |
| Audio | HDMI / S-PDIF / 3.5 mm L-PCM (`i2s2hdmi = <1>` on `aml_tdmb`) |
| GPU / Kernel | Mali-G52 Bifrost (`r47p0`) on **Amlogic kernel-5.15** |
| DRM | Stock OP-TEE, G12 DRM shims, Widevine and ClearKey. Security level unverified. |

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

## Check a matching OTA and target-files pair

Run `python3 scripts/check-b922-release.py TARGET_FILES.zip OTA.zip` on the
final pair before testing. The checker compares the four stock TEE binaries
and six trusted applications byte for byte with this checkout, checks ARM32
headers on the client and shims, and requires the init file and Widevine APEX.
The check expects a B922 non-A/B update with the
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
later add-ons.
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
