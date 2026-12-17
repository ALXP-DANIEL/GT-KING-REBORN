#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#
# Pure Google TV ("Amati") overlay (enabled with WITH_GOOGLETV=true).
# Run `bash scripts/fetch-googletv.sh` (or `WITH_GOOGLETV=true bash scripts/build-b922.sh setup`)
# to unpack the entire MindTheGapps 17.0.0 arm64 ATV-gtv zip into ./prebuilt/.
#

GTV_PREBUILT_MK := device/beelink/galilei_b922/googletv/prebuilt/googletv-generated.mk

ifneq ($(wildcard $(GTV_PREBUILT_MK)),)
$(call inherit-product, $(GTV_PREBUILT_MK))
else
$(warning WITH_GOOGLETV=true is set, but $(GTV_PREBUILT_MK) is missing — run scripts/fetch-googletv.sh)
endif
