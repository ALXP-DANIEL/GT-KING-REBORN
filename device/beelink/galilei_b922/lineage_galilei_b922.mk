#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

# Not set in time to check, so set before everything else
PRODUCT_IS_ATV := true

# Inherit some common AOSP stuff
$(call inherit-product, device/google/atv/products/atv_base.mk)

# Inherit some common Lineage stuff
$(call inherit-product, vendor/lineage/config/common_full_tv.mk)

# Inherit device configuration
$(call inherit-product, $(LOCAL_PATH)/device.mk)

## Device identifier. This must come after all inclusions
PRODUCT_BRAND := Beelink
PRODUCT_DEVICE := galilei_b922
PRODUCT_MANUFACTURER := AZW
PRODUCT_MODEL := Beelink GT-King
PRODUCT_NAME := lineage_galilei_b922

TARGET_BOOT_ANIMATION_RES := 1080

PRODUCT_GMS_CLIENTID_BASE := android-droid-tv

PRODUCT_BUILD_PROP_OVERRIDES += \
    BuildDesc="galilei-userdebug 9 PPR1.180610.011 20201028 test-keys" \
    BuildFingerprint=Amlogic/galilei/galilei:9/PPR1.180610.011/20201028:userdebug/test-keys \
    SystemName=galilei_b922
