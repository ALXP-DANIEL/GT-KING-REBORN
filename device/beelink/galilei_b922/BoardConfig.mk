#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

DEVICE_PATH := device/beelink/galilei_b922

## Bluetooth
BOARD_HAVE_BLUETOOTH := true

## Bootloader
TARGET_BOOTLOADER_BOARD_NAME := galilei_b922

## DTB
# Kleaf creates a Rev A + Rev B dtb.img. This name is the fallback for
# builds without a generated DTB image.
TARGET_DTB_NAME := g12b_s922x_galilei_b922_a
TARGET_DTBO_NAME := android_overlay_dt
BOARD_KERNEL_SEPARATED_DTBO := true

## Kernel (LineageOS 24.0 / Amlogic kernel-5.15 via Kleaf)
TARGET_KERNEL_PLATFORM_TARGET := galilei_b922
TARGET_KERNEL_SOURCE := vendor/beelink/galilei_b922-build

## Kernel modules
BOOT_KERNEL_MODULES := $(strip $(shell cat $(DEVICE_PATH)/ramdisk.modules.load))
RECOVERY_KERNEL_MODULES := $(BOOT_KERNEL_MODULES)

BOARD_RECOVERY_KERNEL_MODULES_LOAD := $(RECOVERY_KERNEL_MODULES)
BOARD_VENDOR_KERNEL_MODULES_LOAD := $(strip $(shell cat $(DEVICE_PATH)/vendor_dlkm.modules.load))
BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD := $(BOOT_KERNEL_MODULES)

## Partitions
# 3 GiB dynamic group + 4 MiB overhead preserves the stock data offset.
BOARD_SUPER_PARTITION_SIZE := 3225419776

## Properties
TARGET_VENDOR_PROP += $(DEVICE_PATH)/vendor.prop

## Wi-Fi (AP6356S / BCM4356A2 on B922; bcmdhd 101.10.591 SDIO)
BOARD_HOSTAPD_PRIVATE_LIB := lib_driver_cmd_bcmdhd
BOARD_WLAN_DEVICE := bcmdhd
BOARD_WPA_SUPPLICANT_DRIVER := NL80211
BOARD_WPA_SUPPLICANT_PRIVATE_LIB := lib_driver_cmd_bcmdhd
WIFI_DRIVER_FW_PATH_STA := "fw_bcm4356a2_ag.bin"
WIFI_DRIVER_FW_PATH_AP := "fw_bcm4356a2_ag_apsta.bin"
WIFI_DRIVER_FW_PATH_P2P := "fw_bcm4356a2_ag_p2p.bin"
WIFI_DRIVER_FW_PATH_PARAM := "/sys/module/dhd/parameters/firmware_path"
WPA_SUPPLICANT_VERSION := VER_0_8_X

# MindTheGapps is already in the product. Avoid reserving another 552 MB
# for sideloaded add-ons. WITH_GMS would also select a separate GMS package.
ifneq ($(WITH_GOOGLETV),false)
WITHOUT_RESERVED_SIZE := true
endif

## Include the common tree BoardConfig makefile
include device/amlogic/g12-common/BoardConfigCommon.mk

# Match Amlogic's bundled Google image format. Both G12 fstabs support
# these read-only filesystems. Keep inherited ext4 defaults for plain ATV.
ifneq ($(WITH_GOOGLETV),false)
BOARD_PRODUCTIMAGE_FILE_SYSTEM_TYPE := erofs
BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE := erofs
BOARD_SYSTEM_EXTIMAGE_FILE_SYSTEM_TYPE := erofs
endif

# Override the common 800 MiB default after inheritance. Match stock B922
# and the DTB to keep the subsequent eMMC partition offsets unchanged.
BOARD_CACHEIMAGE_PARTITION_SIZE := 1174405120

## Include the proprietary BoardConfig makefile (optional until blobs extracted)
-include vendor/beelink/galilei_b922/BoardConfigVendor.mk

# Override G12's full-only input_zip handling and unchecked DTB write.
TARGET_RELEASETOOLS_EXTENSIONS := device/beelink/galilei_b922/releasetools
