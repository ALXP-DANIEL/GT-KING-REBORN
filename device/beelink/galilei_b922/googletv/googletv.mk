#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#
# Pure Google TV ("Amati") overlay (enabled with WITH_GOOGLETV=true).
#
# Combines:
#   - MindTheGapps/vendor_gapps_tv (branch: cinnamonbun, Android 17) with GMS_VARIANT=minimal
#     for Play Store TV (Tubesky), GmsCore TV, Google Assistant (Katniss),
#     Google TV Remote (AtvRemoteService), Setup Wizard (SetupWraithPrebuilt), GoogleTTS.
#   - Extracted Android 17 Google TV ("Amati") prebuilts from
#     MindTheGapps-17.0.0-arm64-ATV-gtv-20261209_055924.zip:
#       * TVLauncherXPrebuilt (Google TV Home / launcherx)
#       * TVDreamXPrebuilt    (Google TV Ambient Mode)
#       * LatinIMEGoogleTvPrebuilt (Gboard for TV)
#       * Official Amati sysconfig, privapp-permissions, and default-permissions XMLs.
#

GMS_VARIANT := minimal
$(call inherit-product-if-exists, vendor/gapps_tv/arm64/arm64-vendor.mk)

PRODUCT_PACKAGES += \
    TVLauncherXPrebuilt \
    TVDreamXPrebuilt \
    LatinIMEGoogleTvPrebuilt

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/googletv/permissions/privapp-permissions-atv-amati-product.xml:$(TARGET_COPY_OUT_PRODUCT)/etc/permissions/privapp-permissions-atv-amati-product.xml \
    $(LOCAL_PATH)/googletv/sysconfig/amati_experience.xml:$(TARGET_COPY_OUT_PRODUCT)/etc/sysconfig/amati_experience.xml \
    $(LOCAL_PATH)/googletv/default-permissions/default-atv-amati-permissions.xml:$(TARGET_COPY_OUT_PRODUCT)/etc/default-permissions/default-atv-amati-permissions.xml
