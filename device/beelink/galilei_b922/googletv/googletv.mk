#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#
# Pure Google TV ("Amati") overlay (enabled with WITH_GOOGLETV=true).
# Run `bash scripts/fetch-googletv.sh` (or `WITH_GOOGLETV=true bash scripts/build-b922.sh setup`)
# to unpack the entire MindTheGapps 17.0.0 arm64 ATV-gtv zip into ./prebuilt/.
#

ifneq ($(wildcard $(LOCAL_PATH)/googletv/prebuilt/googletv-generated.mk),)
$(call inherit-product, $(LOCAL_PATH)/googletv/prebuilt/googletv-generated.mk)
else
$(warning WITH_GOOGLETV=true is set, but googletv/prebuilt/googletv-generated.mk is missing — run scripts/fetch-googletv.sh)
endif
