#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

## Bluetooth (AP6356S / BCM43569A2 on UART_A /dev/ttyS1)
PRODUCT_PACKAGES += \
    libbt-vendor

$(call soong_config_set,brcm_libbt,bdroid_buildcfg_include_dir,$(LOCAL_PATH)/bluetooth/include)
$(call soong_config_set,brcm_libbt,custom_bt_config,//$(LOCAL_PATH):vnd_galilei_b922.txt)

## Bluetooth firmware (B922 AP6356S / AP6398S blobs take precedence)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/firmware/bluetooth/bcm43569a2.hcd:$(TARGET_COPY_OUT_VENDOR)/etc/bluetooth/bcm43569a2.hcd \
    $(LOCAL_PATH)/firmware/bluetooth/BCM4359C0.hcd:$(TARGET_COPY_OUT_VENDOR)/etc/bluetooth/BCM4359C0.hcd \
    $(LOCAL_PATH)/firmware/bluetooth/bt_vendor.conf:$(TARGET_COPY_OUT_VENDOR)/etc/bluetooth/bt_vendor.conf
include hardware/broadcom/libbt/firmware/bluetooth.mk

## Factory
PRODUCT_HOST_PACKAGES += \
    aml_image_packer

## IR Remote & Keylayout (Beelink GT-King stock IR table)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/remote/remote.cfg:$(TARGET_COPY_OUT_VENDOR)/etc/remote.cfg \
    $(LOCAL_PATH)/remote/remote.tab1:$(TARGET_COPY_OUT_VENDOR)/etc/remote.tab1 \
    $(LOCAL_PATH)/remote/remote.tab2:$(TARGET_COPY_OUT_VENDOR)/etc/remote.tab2 \
    $(LOCAL_PATH)/remote/remote.tab3:$(TARGET_COPY_OUT_VENDOR)/etc/remote.tab3 \
    $(LOCAL_PATH)/keylayout/Vendor_0001_Product_0001.kl:$(TARGET_COPY_OUT_VENDOR)/usr/keylayout/Vendor_0001_Product_0001.kl

## Board-specific init actions imported by G12 init.amlogic.rc
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/init/init.amlogic.target.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/hw/init.amlogic.target.rc

## Platform
TARGET_AMLOGIC_SOC := g12b

## TEE (B922 stock OP-TEE + Widevine L1 shims)
B922_WITH_TEE ?= true
TARGET_HAS_TEE := $(B922_WITH_TEE)
ifeq ($(TARGET_HAS_TEE),true)
include $(LOCAL_PATH)/tee/tee.mk
else ifneq ($(TARGET_HAS_TEE),false)
$(error B922_WITH_TEE must be true or false)
endif

## Soong Namespaces
PRODUCT_SOONG_NAMESPACES += \
    $(LOCAL_PATH) \
    hardware/broadcom/libbt

## Wi-Fi firmware (B922 AP6356S / AP6398S blobs take precedence)
WIFI_FIRMWARE_OUT_PATH := $(TARGET_COPY_OUT_VENDOR)/lib/firmware
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/firmware/wifi/fw_bcm4356a2_ag.bin:$(WIFI_FIRMWARE_OUT_PATH)/fw_bcm4356a2_ag.bin \
    $(LOCAL_PATH)/firmware/wifi/fw_bcm4356a2_ag_apsta.bin:$(WIFI_FIRMWARE_OUT_PATH)/fw_bcm4356a2_ag_apsta.bin \
    $(LOCAL_PATH)/firmware/wifi/fw_bcm4356a2_ag_p2p.bin:$(WIFI_FIRMWARE_OUT_PATH)/fw_bcm4356a2_ag_p2p.bin \
    $(LOCAL_PATH)/firmware/wifi/nvram_ap6356.txt:$(WIFI_FIRMWARE_OUT_PATH)/nvram_ap6356.txt \
    $(LOCAL_PATH)/firmware/wifi/fw_bcm4359c0_ag.bin:$(WIFI_FIRMWARE_OUT_PATH)/fw_bcm4359c0_ag.bin \
    $(LOCAL_PATH)/firmware/wifi/fw_bcm4359c0_ag_apsta.bin:$(WIFI_FIRMWARE_OUT_PATH)/fw_bcm4359c0_ag_apsta.bin \
    $(LOCAL_PATH)/firmware/wifi/fw_bcm4359c0_ag_p2p.bin:$(WIFI_FIRMWARE_OUT_PATH)/fw_bcm4359c0_ag_p2p.bin \
    $(LOCAL_PATH)/firmware/wifi/nvram_ap6398s.txt:$(WIFI_FIRMWARE_OUT_PATH)/nvram_ap6398s.txt
include hardware/broadcom/wlan/bcmdhd/firmware/wifi.mk

## Google TV (MindTheGapps 17.0 ATV + Google TV Home / Ambient Mode)
WITH_GOOGLETV ?= true
ifeq ($(WITH_GOOGLETV),true)
$(call inherit-product, $(LOCAL_PATH)/googletv/googletv.mk)
else ifneq ($(WITH_GOOGLETV),false)
$(error WITH_GOOGLETV must be true or false)
endif

## Inherit from the common tree product makefile
$(call inherit-product, device/amlogic/g12-common/g12.mk)

## Inherit from the proprietary files makefile (optional until blobs extracted)
$(call inherit-product-if-exists, vendor/beelink/galilei_b922/galilei_b922-vendor.mk)
