#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#
# Pure Google TV ("Amati") overlay (enabled with WITH_GOOGLETV=true).
# Full file-for-file parity with MindTheGapps-17.0.0-arm64-ATV-gtv.
#

GMS_VARIANT := minimal
$(call inherit-product-if-exists, vendor/gapps_tv/arm64/arm64-vendor.mk)

PRODUCT_PACKAGES += \
    TVLauncherXPrebuilt \
    TVDreamXPrebuilt \
    AtvAxel \
    TvContextAgenticServices \
    LatinIMEGoogleTvPrebuilt \
    GooglePartnerSetup

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/googletv/prebuilt/framework/com.android.libraries.tv.tvsystem.jar:$(TARGET_COPY_OUT_SYSTEM_EXT)/framework/com.android.libraries.tv.tvsystem.jar \
    $(LOCAL_PATH)/googletv/permissions/com.android.libraries.tv.tvsystem.xml:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/permissions/com.android.libraries.tv.tvsystem.xml \
    $(LOCAL_PATH)/googletv/prebuilt/KidsGmsCorePrebuiltTv.apk:$(TARGET_COPY_OUT_PRODUCT)/priv-app/PrebuiltGmsCorePano/m/independent/KidsGmsCorePrebuiltTv.apk \
    $(LOCAL_PATH)/googletv/permissions/privapp-permissions-atv-amati-product.xml:$(TARGET_COPY_OUT_PRODUCT)/etc/permissions/privapp-permissions-atv-amati-product.xml \
    $(LOCAL_PATH)/googletv/sysconfig/amati_experience.xml:$(TARGET_COPY_OUT_PRODUCT)/etc/sysconfig/amati_experience.xml \
    $(LOCAL_PATH)/googletv/default-permissions/default-atv-amati-permissions.xml:$(TARGET_COPY_OUT_PRODUCT)/etc/default-permissions/default-atv-amati-permissions.xml \
    $(LOCAL_PATH)/googletv/prebuilt/overlay/ConnectivityOverlayTV.apk:$(TARGET_COPY_OUT_PRODUCT)/overlay/ConnectivityOverlayTV.apk \
    $(LOCAL_PATH)/googletv/prebuilt/overlay/GTVSConfigOverlayX.apk:$(TARGET_COPY_OUT_PRODUCT)/overlay/GTVSConfigOverlayX.apk \
    $(LOCAL_PATH)/googletv/prebuilt/overlay/GTVSSettingsProviderOverlayX.apk:$(TARGET_COPY_OUT_PRODUCT)/overlay/GTVSSettingsProviderOverlayX.apk \
    $(LOCAL_PATH)/googletv/prebuilt/overlay/TvSettingsFeatureStringsOverlay.apk:$(TARGET_COPY_OUT_PRODUCT)/overlay/TvSettingsFeatureStringsOverlay.apk \
    $(LOCAL_PATH)/googletv/prebuilt/overlay/TvSettingsGmsResOverlay.apk:$(TARGET_COPY_OUT_PRODUCT)/overlay/TvSettingsGmsResOverlay.apk \
    $(LOCAL_PATH)/googletv/prebuilt/overlay/TvSettingsGoogleResOverlay.apk:$(TARGET_COPY_OUT_PRODUCT)/overlay/TvSettingsGoogleResOverlay.apk \
    $(LOCAL_PATH)/googletv/prebuilt/overlay/TvSettingsVendorResOverlay.apk:$(TARGET_COPY_OUT_PRODUCT)/overlay/TvSettingsVendorResOverlay.apk
