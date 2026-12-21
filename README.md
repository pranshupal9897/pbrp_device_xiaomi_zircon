# PitchBlack Recovery Project (PBRP `R12.1`) — Xiaomi Redmi Note 13 Pro+ 5G (`zircon` / `mt6886`)

**Maintainer:** PR (`@Thetradergod`)  
**Branch / Manifest:** PitchBlack Recovery `android-12.1` (`manifest_pb`, `vendor_boot` v4, Virtual A/B)  
**GitHub Actions Cloud Builder:** [`.github/workflows/build_pbrp.yml`](.github/workflows/build_pbrp.yml)

## Verified Release Variants (`Enforcing` & `Permissive`)

Flash the `.img` whose **kernel vermagic & SELinux mode** match your installed ROM (`boot.img` stays from your ROM):

| Mode | File | Target ROM / Kernel | Size | SHA-256 |
| --- | --- | --- | --- | --- |
| **Enforcing** | `PitchBlack-R12.1-Unofficial-zircon-Enforcing-HyperOS1_5.15.123-vendor_boot.img` | **HyperOS 1.0** (`5.15.123-android13-8`) | 67,108,864 B | `7099ce44326e006ff32612e79a2650705d7c91162c922645bcb149f7920c970b` |
| **Enforcing** | `PitchBlack-R12.1-Unofficial-zircon-Enforcing-Stock_5.15.180-vendor_boot.img` | **Stock HyperOS 2 / 3** (`5.15.180-android13-8`) | 67,108,864 B | `e21183146e98a63f401f76e8f05e37525404a142838cf6955f9f2a7dcbf2f5e9` |
| **Enforcing** | `PitchBlack-R12.1-Unofficial-zircon-Enforcing-AOSP_5.15.194-vendor_boot.img` | **AOSP / InfinityX** (`5.15.194-android13-8`, Enforcing) | 67,108,864 B | `6719a80e307d535e0eaa4f47a4b86182a2637d48e85cf72c95dcf0749bb69786` |
| **Permissive** | `PitchBlack-R12.1-Unofficial-zircon-Permissive-ColorOS_5.15.194-vendor_boot.img` | **ColorOS 16.x Port** (`5.15.194-android13-8`, Permissive) | 67,108,864 B | `aa303f4b3885ee3bc69aa1369fc3cc022d2c13b52bd948fdbee8f5a6db10bf5b` |
| **Permissive** | `PitchBlack-R12.1-Unofficial-zircon-Permissive-MYUI8_Nebula_5.15.94-vendor_boot.img` | **MYUI 8 / Nebula Kernel** (`5.15.94-nebula`, Permissive) | 67,108,864 B | `df9df0e8023a981cdbd52b07599fee2dab7b0469df89e8c1fa8642559cf5717a` |

## Permanent `zircon` Bring-Up & CI Bug Fixes Included
- **Smooth 60Hz UI + Native 20:9 Theme (`patch_pbrp_source.py`, `pbrp_theme/`):**
  - Patches `gui/gui.cpp` `loopTimer()` (`500ms` drag stall -> `16.6ms`, adds idle `usleep(1000)` -> **0.0% idle CPU**).
  - Native `1080x2307` 20:9 layout + fixed `Tools` grid (`51x51` `su`/`fastbootd_tool`/`mount_tool` icons eliminating `(0,0)` text overlap & blank cards) + `PR (@Thetradergod)` maintainer credits in Splash, Header & About.
  - Automated CI post-baker (`scripts/finalize_ci_vendor_boot.py`) runs in `.github/workflows/build_pbrp.yml` so future cloud builds never revert to upstream `1080x1920` `twres/`, never omit `/system/bin/mkfs.f2fs`, and assert **0 missing SELinux types**.
- **SAR System Mount & Working Terminal (`partitionmanager.cpp`, `data.cpp`):**
  - Keeps `pb_mount_system_as_root=1` across `/persist/.pbrps` loads so `/system_root` mounts cleanly without `ELOOP` shadowing `/system/bin/sh` (**0** `Is_Mounted` errors).
- **Hardware Flashlight (`gui/action.cpp`, matching `.ko`s):**
  - Dynamic `max_brightness` scaling/clamping (`255`) + `zircon_torch0`/`zircon_torch1` LED fallback.
- **Universal FBEv2 Decrypt, Haptics & `fastbootd` (`overrideprops.sh`, `manifest.xml`, `init.recovery.usb.rc`):**
  - `keystore2` VINTF `hidl.manager@1.2`, dynamic `system`/`vendor`/`my_manifest` `lptools` prop sync, `awinic_haptic` deadlock guard (`0640`), `vibratorfeature` HAL in recovery & `fastbootd`, and `0x4EE0`/`0xD001` USB gadget transitions.
- **Multi-ROM Repacker (`scripts/build_zircon_pbrp_vb.py`):** Preserves CI `*_property_contexts` & `vendor_file_contexts` alongside ROM `sepolicy`-safe service contexts while swapping kernel `.ko`s, `dtb`, `cmdline`, and `first_stage_ramdisk`.

## Flashing (Bootloader Mode)
```cmd
fastboot flash vendor_boot_ab PitchBlack-R12.1-Unofficial-zircon-Enforcing-HyperOS1_5.15.123-vendor_boot.img
fastboot reboot recovery
```
*(Pick `Enforcing` for HyperOS/Stock/AOSP or `Permissive` for ColorOS/MYUI ports matching your ROM kernel.)*
