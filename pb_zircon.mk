#
# Copyright (C) 2026 PitchBlack Recovery Project - zircon (@Thetradergod)
# SPDX-License-Identifier: Apache-2.0
#

# Inherit base Android 64-bit + virtual A/B vendor_boot ramdisk configs
$(call inherit-product, $(SRC_TARGET_DIR)/product/base.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/virtual_ab_ota/launch_with_vendor_ramdisk.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/emulated_storage.mk)

# Inherit PitchBlack common config (links vendor/pb/config/common.mk -> vendor/twrp/config/common.mk)
$(call inherit-product, vendor/pb/config/common.mk)

# Device specific configs
$(call inherit-product, device/xiaomi/zircon/device.mk)

# Device identifiers
PRODUCT_DEVICE := zircon
PRODUCT_NAME := pb_zircon
PRODUCT_BRAND := Redmi
PRODUCT_MODEL := 23090RA98G
PRODUCT_MANUFACTURER := Xiaomi
BOARD_VENDOR := xiaomi
TARGET_VENDOR := xiaomi

# PitchBlack Build Info (leave PB_DEVICE_MODEL unset so Android.mk defines -DPB_DEVICE_MODEL='"zircon"')
MAINTAINER := PR (@Thetradergod)
PB_OFFICIAL := false

# Vendor boot recovery indicator (ro.pb.maintainer is set in system.prop)
PRODUCT_PROPERTY_OVERRIDES += \
    ro.twrp.vendor_boot=true
