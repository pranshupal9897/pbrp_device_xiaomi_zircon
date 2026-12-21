# PitchBlack Recovery Project (PBRP) Device Tree — Redmi Note 13 Pro+ 5G (`zircon` / `mt6886`)

**Maintainer:** PR (`@Thetradergod`)  
**Branch / Manifest:** PitchBlack Recovery `android-12.1` (`manifest_pb`, `vendor_boot` v4, Virtual A/B)  
**GitHub Actions Cloud Builder:** `.github/workflows/build_pbrp.yml`

## Included `zircon` Bring-Up & Bug Fixes (Zero Known Regressions)
- **Exact `vendor_boot` v4 Geometry & Clean Enforcing Cmdline (`BoardConfig.mk`):** `67,108,864 B` partition, `dtb=275,488 B`, `page_size=4096`, `bootopt=64S3,32N2,64N2` (SELinux Enforcing compatible across Stock/AOSP/ColorOS/HyperOS), `OF_DYNAMIC_FULL_SIZE` super size `9,122,611,200`.
- **Display & Flashlight (`BoardConfig.mk`):** `1220x2712 @ 120 Hz`, `TW_Y_OFFSET=106`, `TW_H_OFFSET=-106`, `TW_MAX_BRIGHTNESS=16383`, `TW_DEFAULT_BRIGHTNESS=8000`, `PB_TORCH_PATH="/sys/class/leds/zircon_torch0"`, `PB_TORCH_MAX_BRIGHTNESS=255`, `PB_TORCH_BRIGHTNESS_MAX=255`, `thermal_zone47`.
- **Universal KeyMint 2.0 + `keystore2` FBEv2 Decryption (`overrideprops.sh`, `manifest.xml`, `tee-supplicant.rc`):**
  - `android.hidl.manager@1.2::IServiceManager/default` in `system/etc/vintf/manifest.xml` (`keystore.crash_count=0`).
  - Dynamic `overrideprops.sh` (`on post-fs`) maps/mounts active `system` + `vendor` via `lptools`, extracts `ro.build.version.release`, `ro.build.version.security_patch`, and `ro.vendor.build.security_patch` (supporting `/system/build.prop`, `/system/system/build.prop`, `/my_manifest/build.prop`, `/my_product/build.prop`, `/vendor/build.prop`), cleanly unmounts/unmaps, and sets `crypto.ready=1`.
- **Zero-Lag & Deadlock-Free LRA Haptics (`runatboot.sh`, `postrecoveryboot.sh`, `postfastboot.sh`, `init.recovery.mt6886.rc`):**
  - Restricts `awinic_haptic` `0-005a`/`1-005a` `custom_wave` (`0640 root:root`) to eliminate `effect_id=197` (`aw86927_rtp_work_routine`) kernel workqueue deadlocks.
  - Starts `vibratorfeature-hal-service` (`libc++_a15.so` preload) in **both** Normal Recovery (`zircon.postinit.vibrator=1` via `runatboot.sh`/`postrecoveryboot.sh`) **and** `fastbootd` (`ro.twrp.fastbootd=1` & `runatboot.sh`/`postfastboot.sh`), eliminating `AServiceManager_getService()` touch stalls.
- **Clean `fastbootd` & ADB USB Gadget Switching (`init.recovery.usb.rc`):**
  - Non-clashing configfs USB triggers: `init.rc` owns `0x18D1:0xD001` (`adb`/`sideload`) and `0x18D1:0x4EE0` (`fastbootd`) UDC binds cleanly while `init.recovery.usb.rc` manages `stop fastbootd`/`stop adbd`, `idVendor` reset, and `0x2717:0xFF48` (`mtp,adb`).
- **Format Data & Fstab Fixes:** `/metadata` `f2fs`, `/usb_otg` FAT32/exFAT/NTFS/ext4, `miteelog` disabled, `mkfs.f2fs` symlink, `health-hal-2-1`.

## Important `vendor_boot` Kernel Matching Note
Match `lib/modules/*.ko`, `first_stage_ramdisk/`, `dtb`, and `cmdline` to your installed ROM's kernel (`build_zircon_ofox_vb.py`) across `5.15.104`, `5.15.167`, `5.15.194`, and `5.15.94-nebula`.

## Flashing (Bootloader Mode)
```bash
fastboot flash vendor_boot PitchBlack-Unofficial-zircon-vendor_boot.img
fastboot reboot recovery
```
