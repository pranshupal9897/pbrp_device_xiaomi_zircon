# PitchBlack Recovery Project (PBRP `R12.1`) — Xiaomi Redmi Note 13 Pro+ 5G (`zircon` / `mt6886`)

**Maintainer:** PR (`@Thetradergod`)  
**Branch / Manifest:** PitchBlack Recovery `android-12.1` (`manifest_pb`, `vendor_boot` v4, Virtual A/B)  
**GitHub Actions Cloud Builder:** [`.github/workflows/build_pbrp.yml`](.github/workflows/build_pbrp.yml)

## Release Downloads (`Enforcing` & `Permissive` — 2 Files Only)

Currently published release artifacts (`R12.1-zircon`) built with `5.15.123` modules + prior UI/SAR/Torch/fastbootd fixes (note: the latest FBEv2 retry/cancel + 120Hz lag/hang source updates on `main` are queued for the updated CI build and release refresh):

| Mode | File | Kernel / Mode | Size | SHA-256 |
| --- | --- | --- | --- | --- |
| **Enforcing** | `PitchBlack-R12.1-Unofficial-zircon-Enforcing-vendor_boot.img` | `5.15.123-android13-8` (`bootopt=64S3,32N2,64N2`) | 67,108,864 B | `7099ce44326e006ff32612e79a2650705d7c91162c922645bcb149f7920c970b` |
| **Permissive** | `PitchBlack-R12.1-Unofficial-zircon-Permissive-vendor_boot.img` | `5.15.123-android13-8` (`androidboot.selinux=permissive`) | 67,108,864 B | `2f9185caeb00f3b752b4f1a7db80001d3b15bc539ee948cdb262dc300ee3ad07` |

*(Need a custom kernel module set for another port kernel? Use [`scripts/build_zircon_pbrp_vb.py`](scripts/build_zircon_pbrp_vb.py) locally.)*

## Latest Device Tree Changelog (UI Lag/Hang + FBEv2 Retry/Cancel Fixes)
- **Zero-Lag 120Hz UI, Non-Blocking AIDL Haptics & Fast DRM Page Flips (`BoardConfig.mk`, `patch_pbrp_source.py`, `pbrp_theme/ui.xml`, `runatboot.sh`):**
  - Upgrades `TW_FRAMERATE := 120` and rewrites `gui/gui.cpp` `loopTimer()` to drain up to 128 buffered input events per frame and sleep via kernel `poll()` instead of busy-waiting or starving touch packets (fixing 148–914 ms touch/scroll stalls).
  - Offloads `minuitwrp/events.cpp` `IVibrator/vibratorfeature` Binder calls to a single persistent background worker thread with a cached binder handle (**0 ms UI-thread stall** instead of per-tap Binder lookup + `aw86927` I2C wait loops).
  - Patches `minuitwrp/graphics_drm.cpp` `update_plane_fb()` to use non-modeset `FB_ID`-only atomic commits with modeset fallback (avoiding per-frame MediaTek `mtk_crtc_update_ddp_state` modesets and `kmsg` spam).
  - Fixes shared `static` state bugs in `gui/text.cpp` (per-widget 1 Hz clock/temp refresh) and `gui/button.cpp` (per-instance `renderHighlight`), reduces `progress_bar` redraw rate (`150 fps` -> `30 fps`), and sets `schedutil` `500 us` ramp rates in `runatboot.sh`.
- **Upgraded `5.15.123` Recovery Modules + Torch/Haptic `.ko`s & AVB-Clean Fstab (`recovery/root/lib/modules/`, `prebuilt/dtb`):**
  - Bundles all `211` `.ko` modules + `modules.*` (`216` files) including `flashlight.ko`, `zircon_lm3644.ko`, `v4l2-fwnode.ko`, `v4l2-async.ko`, `mtk_bp_thl.ko`, and `haptic.ko` directly in `lib/modules/`, matching `275,426 B` DTB, and AVB-clean `first_stage_ramdisk/fstab.*`.
- **Native 20:9 Theme & Automated Zero-Bug CI Baker (`pbrp_theme/`, `finalize_ci_vendor_boot.py`):**
  - Native `1080x2307` 20:9 layout + `51x51` `su`/`fastbootd_tool`/`mount_tool` icons eliminating `(0,0)` text overlap & blank Tools cards + `PR (@Thetradergod)` maintainer credits in Splash, Header & About.
  - CI post-processor automatically overlays 20:9 `pbrp_theme/`, deletes 0-byte `twres/pbrp_theme`, adds `/system/bin/mkfs.f2fs -> /system/bin/make_f2fs`, enforces all `textplacementmain="3"` icons `<= 51px`, asserts `500000000` absent, kernel modules, `Change_System_Root` SAR fix, `thermal_zone47`, and emits ONLY the clean **Enforcing + Permissive** pair + `sha256sums.txt`.
- **Universal FBEv2 Decrypt, Retry/Cancel State, Haptics & `fastbootd` (`patch_pbrp_source.py`, `pbrp_theme/portrait.xml`, `overrideprops.sh`, `manifest.xml`):**
  - Preserves metadata-decrypted `/dev/block/dm-*` mapping in `Find_Actual_Block_Device()`, stops `check_encrypt_status()` from unmounting `/data` after `Cancel`, populates `tw_settings_path` for `/data/media/PBRP/.pbrps`, clears `tw_crypto_password` / `tw_crypto_display` on decrypt failure or cancel, fails fast on Gatekeeper rejection, and adds `spblob v4` support (`A14-A16`).
  - `keystore2` VINTF `hidl.manager@1.2`, dynamic `lptools` prop sync, `awinic_haptic` `custom_wave` `0640`, `vibratorfeature` HAL in recovery & `fastbootd`, and `0x4EE0`/`0xD001` USB gadget transitions.

## Flashing (Bootloader Mode)
```cmd
fastboot flash vendor_boot_ab PitchBlack-R12.1-Unofficial-zircon-Enforcing-vendor_boot.img
fastboot reboot recovery
```
*(Flash `Enforcing` for SELinux Enforcing ROMs, or `Permissive` if your ROM requires `androidboot.selinux=permissive`.)*
