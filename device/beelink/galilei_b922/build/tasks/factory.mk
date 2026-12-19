#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

ifneq ($(filter galilei_b922,$(TARGET_DEVICE)),)

FACTORY_PATH := device/beelink/galilei_b922/factory
VENDOR_PATH := vendor/beelink/galilei_b922

PRODUCT_INSTALL_OUT := $(PRODUCT_OUT)/aml_install
PRODUCT_UPGRADE_OUT := $(PRODUCT_OUT)/aml_upgrade
AML_IMAGE_TOOL := $(HOST_OUT_EXECUTABLES)/aml_image_packer$(HOST_EXECUTABLE_SUFFIX)

INSTALLED_AML_INSTALL_PACKAGE_TARGET := $(PRODUCT_OUT)/aml_install_package.img
INSTALLED_AML_UPGRADE_PACKAGE_TARGET := $(PRODUCT_OUT)/aml_upgrade_package.img

# $(1): source file, $(2): staging directory, $(3): destination name if it differs
define aml-copy-file
$(hide) $(ACP) $(1) $(2)/$(strip $(if $(3),$(3),$(notdir $(1))))
endef

# Stages a package directory and hands it to the image packer.
# Uses the B922 DDR4 stock bootloader (with bl33 chain-load hook) + bl33.img.
define aml-build-package
$(hide) mkdir -p $(1)
	$(call aml-copy-file,$(VENDOR_PATH)/radio/bootloader.img,$(1),u-boot.bin)
	$(hide) test -s $(VENDOR_PATH)/radio/bl33.img && test "$$(wc -c < $(VENDOR_PATH)/radio/bl33.img)" -le 1310720 || { echo "bl33.img must fit the 0x140000-byte preboot read"; exit 1; }
	$(call aml-copy-file,$(VENDOR_PATH)/radio/bl33.img,$(1),bl33.img)
	$(call aml-copy-file,$(PRODUCT_OUT)/logo.img,$(1))
	$(call aml-copy-file,$(FACTORY_PATH)/aml_sdc_burn.ini,$(1))
	$(call aml-copy-file,$(FACTORY_PATH)/$(2),$(1),image.cfg)
	$(call aml-copy-file,$(FACTORY_PATH)/platform.conf,$(1))
	$(call aml-copy-file,$(PRODUCT_OUT)/boot.img,$(1))
	$(call aml-copy-file,$(PRODUCT_OUT)/recovery.img,$(1))
	$(call aml-copy-file,$(INSTALLED_2NDBOOTLOADER_TARGET),$(1),dtb.img)
	$(call aml-copy-file,$(PRODUCT_OUT)/dtbo.img,$(1))
	$(call aml-copy-file,$(PRODUCT_OUT)/$(3),$(1),super.img)
	$(call aml-copy-file,$(PRODUCT_OUT)/vbmeta.img,$(1))
	$(if $(4),$(call aml-copy-file,$(4),$(1)))
	$(hide) python3 $(B922_RADIO_CHECK) --staged $(1) $(if $(4),install,upgrade)
	$(hide) python3 $(B922_PACKER) --check-factory $(1) $(if $(4),install,upgrade)
	$(hide) $(AML_IMAGE_TOOL) -r $(1)/image.cfg $(1)/ $@
	$(hide) rm -rf $(1)
	$(hide) echo " $@ created"
endef

B922_RADIO_CHECK := device/beelink/galilei_b922/build/prepare-radio.py
B922_PACKER := device/beelink/galilei_b922/build/make-b922-multidtb.py
# Kleaf builds both revisions into dtb.img, optionally gzip compressed.
B922_PACKAGE_INPUTS := $(INSTALLED_2NDBOOTLOADER_TARGET) $(ACP) $(AML_IMAGE_TOOL) \
    $(B922_PACKER) $(B922_RADIO_CHECK) $(addprefix $(dir $(B922_RADIO_CHECK)),patch-b922-bl33-env.py hook.py b922_sparse.py) \
    $(VENDOR_PATH)/radio/bootloader.img $(VENDOR_PATH)/radio/bl33.img \
    $(FACTORY_PATH)/aml_sdc_burn.ini $(FACTORY_PATH)/platform.conf \
    $(addprefix $(PRODUCT_OUT)/,boot.img recovery.img dtbo.img vbmeta.img logo.img)

$(INSTALLED_AML_INSTALL_PACKAGE_TARGET): $(B922_PACKAGE_INPUTS) $(PRODUCT_OUT)/super_empty.img $(VENDOR_PATH)/radio/misc.img $(FACTORY_PATH)/image_install.cfg
	$(call aml-build-package,$(PRODUCT_INSTALL_OUT),image_install.cfg,super_empty.img,$(VENDOR_PATH)/radio/misc.img)

.PHONY: aml_install
aml_install: $(INSTALLED_AML_INSTALL_PACKAGE_TARGET)

$(INSTALLED_AML_UPGRADE_PACKAGE_TARGET): $(B922_PACKAGE_INPUTS) $(PRODUCT_OUT)/super.img $(FACTORY_PATH)/image_upgrade_chainload.cfg
	$(call aml-build-package,$(PRODUCT_UPGRADE_OUT),image_upgrade_chainload.cfg,super.img)

.PHONY: aml_upgrade
aml_upgrade: $(INSTALLED_AML_UPGRADE_PACKAGE_TARGET)

# Attach the install image only when all three factory inputs are staged.
# Explicit aml_install and aml_upgrade retain their hard prerequisites.
B922_RADIO_FILES := $(addprefix $(VENDOR_PATH)/radio/,bootloader.img bl33.img misc.img)
ifeq ($(words $(wildcard $(B922_RADIO_FILES))),3)
BUILT_TARGET_FILES_ZIPROOT := $(call intermediates-dir-for,PACKAGING,target_files)/$(TARGET_PRODUCT)-target_files
$(BUILT_TARGET_FILES_ZIPROOT).zip: $(BUILT_TARGET_FILES_ZIPROOT)/IMAGES/aml_install_package.img

$(BUILT_TARGET_FILES_ZIPROOT)/IMAGES/aml_install_package.img: $(BUILT_TARGET_FILES_ZIPROOT).zip.list $(PRODUCT_OUT)/aml_install_package.img
	@mkdir -p $(dir $@)
	@cp $(PRODUCT_OUT)/aml_install_package.img $@
	@echo $@ >> $(BUILT_TARGET_FILES_ZIPROOT).zip.list

INSTALLED_RADIOIMAGE_TARGET += $(INSTALLED_AML_INSTALL_PACKAGE_TARGET)

$(BUILT_TARGET_FILES_DIR): $(INSTALLED_RADIOIMAGE_TARGET)
endif

endif
