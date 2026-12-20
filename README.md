# GT-King Reborn · B922

One LineageOS 24.0 product for the Beelink GT-King B922 P0 with 4 GB DDR4.
It runs Android 17 Google TV on an ARM64 5.15 kernel with 32-bit Android
userspace. Both S922X revisions share the same multi-DTB image.

**Experimental firmware.** Hardware boot and Widevine security level remain
unverified. Read the [board identification and factory precautions](docs/HARDWARE.md)
before handling bootloader images. The build scripts do not flash the box.

## Build

Follow the [Linux setup guide](docs/BUILD.md) for the first sync, graphics
extraction, stock P0 bootloader input and BL33 toolchains. Re-run setup after
a sync or when upgrading an existing checkout. Once inputs are staged, use
one command from this repository.

```bash
TOP=~/android/lineage-24.0 bash scripts/build-b922.sh build
```

The build requests the ROM ZIP, factory install image and upgrade image
together. Missing or invalid radio inputs stop the build. Factory firmware
stays out of the OTA.

## Product

| Component | Included |
| --- | --- |
| Google TV | Google TV Home, Play Store, Google services, Assistant, setup wizard and Ambient Mode |
| Kernel | KernelSU-Next v3.4.2 built in, manager APK separate |
| Storage | EROFS for system, system_ext and product |
| Media | Mali graphics, stock B922 OP-TEE, G12 DRM shims and Widevine |
| TV Settings | Read-only Spoofing Hub preview in four settings layouts |

Setup and build apply the same TV Settings page and AdServices visibility
change. The page lists seven features as unavailable and writes no settings.
The [legacy patch review](patches/spoofing-hub/REVIEW.md) describes a separate
source archive. The build excludes that series. KernelSU-Next is required independently.
Old Google TV and TEE environment switches no longer select products.

## Repository map

| Path | Purpose |
| --- | --- |
| [device](device/beelink/galilei_b922) | Product, peripherals, firmware, TV packages and factory rules |
| [kernel](kernel/beelink/galilei_b922-build) | Kleaf configuration, modules and board device trees |
| [local_manifests](local_manifests) | LineageOS and Amlogic sync inputs |
| [patches/tv-settings](patches/tv-settings) | Active TV Settings preview |
| [scripts](scripts) | Setup, input preparation, build and release checks |
| [tests](tests) | Host regression suite |
| [archive](archive) | Retired helper sources excluded from setup |

## Verify

Run `python3 -m unittest discover -s tests -v` for host checks. After building,
[verify the matching target-files and OTA pair](docs/HARDWARE.md#check-a-matching-ota-and-target-files-pair)
before testing the images on hardware.
