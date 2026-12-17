#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

## Stock B922 OP-TEE + Widevine L1 blobs (bridged via g12-common DRM shims)
## Note: vendor/lib/libteec.so and Widevine APEX come from vendor/amlogic/g12-common.
PRODUCT_SOONG_NAMESPACES += \
    device/amlogic/g12-common/compat/drm

PRODUCT_PACKAGES += \
    android.hardware.keymaster@4.1-service \
    liboemcrypto_shim \
    libsecmem_shim

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/tee/bin/tee-supplicant:$(TARGET_COPY_OUT_VENDOR)/bin/tee-supplicant \
    $(LOCAL_PATH)/tee/etc/init/tee-supplicant.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/tee-supplicant.rc \
    $(LOCAL_PATH)/tee/lib/liboemcrypto_vendor.so:$(TARGET_COPY_OUT_VENDOR)/lib/liboemcrypto_vendor.so \
    $(LOCAL_PATH)/tee/lib/libsecmem.so:$(TARGET_COPY_OUT_VENDOR)/lib/libsecmem.so \
    $(LOCAL_PATH)/tee/lib/teetz/2c1a33c0-44cc-11e5-bc3b0002a5d5c51b.ta:$(TARGET_COPY_OUT_VENDOR)/lib/teetz/2c1a33c0-44cc-11e5-bc3b0002a5d5c51b.ta \
    $(LOCAL_PATH)/tee/lib/teetz/526fc4fc-7ee6-4a12-96e3-83da9565bce8.ta:$(TARGET_COPY_OUT_VENDOR)/lib/teetz/526fc4fc-7ee6-4a12-96e3-83da9565bce8.ta \
    $(LOCAL_PATH)/tee/lib/teetz/8efb1e1c-37e5-4326-a5d68c33726c7d57.ta:$(TARGET_COPY_OUT_VENDOR)/lib/teetz/8efb1e1c-37e5-4326-a5d68c33726c7d57.ta \
    $(LOCAL_PATH)/tee/lib/teetz/e043cde0-61d0-11e5-9c260002a5d5c51b.ta:$(TARGET_COPY_OUT_VENDOR)/lib/teetz/e043cde0-61d0-11e5-9c260002a5d5c51b.ta \
    $(LOCAL_PATH)/tee/lib/teetz/e92a43ab-b4c8-4450-aa12b1516259613b.ta:$(TARGET_COPY_OUT_VENDOR)/lib/teetz/e92a43ab-b4c8-4450-aa12b1516259613b.ta \
    $(LOCAL_PATH)/tee/lib/teetz/ff2a4bea-ef6d-11e6-89ccd4ae52a7b3b3.ta:$(TARGET_COPY_OUT_VENDOR)/lib/teetz/ff2a4bea-ef6d-11e6-89ccd4ae52a7b3b3.ta
