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
# Default single DTB target (Rev A). Both _a (g12b_w400_a) and _b (g12b_w400_b)
# are built by kernel/beelink/galilei_b922-build/BUILD.bazel and combined into a
# Rev A + Rev B multi-DTB via scripts/make-b922-multidtb.py.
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
# 64 GB eMMC; adjust if matching a specific dynamic partition table
BOARD_SUPER_PARTITION_SIZE := 3221225472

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

## Include the common tree BoardConfig makefile
include device/amlogic/g12-common/BoardConfigCommon.mk

## Include the proprietary BoardConfig makefile (optional until blobs extracted)
-include vendor/beelink/galilei_b922/BoardConfigVendor.mk
