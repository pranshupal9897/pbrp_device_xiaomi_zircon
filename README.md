# PitchBlack Recovery Project (PBRP `R12.1`) — Xiaomi Redmi Note 13 Pro+ 5G (`zircon` / `mt6886`)

**Maintainer:** PR (`@Thetradergod`)  
**Branch / Manifest:** PitchBlack Recovery `android-12.1` (`manifest_pb`, `vendor_boot` v4, Virtual A/B)  
**GitHub Actions Cloud Builder:** [`.github/workflows/build_pbrp.yml`](.github/workflows/build_pbrp.yml)

## Verified Release Variants (`Enforcing` & `Permissive`)

Flash the `.img` whose **kernel vermagic & SELinux mode** match your installed ROM (`boot.img` stays from your ROM):

| Mode | File | Target ROM / Kernel | Size | SHA-256 |
| --- | --- | --- | --- | --- |
| **Enforcing** | `PitchBlack-R12.1-Unofficial-zircon-Enforcing-HyperOS1_5.15.123-vendor_boot.img` | **HyperOS 1.0** (`5.15.123-android13-8`) | 67,108,864 B | `c46420a3b79f16cea1c5d4231bb4d025365af2b97fce229d1ee492d9e73b3ac1` |
| **Enforcing** | `PitchBlack-R12.1-Unofficial-zircon-Enforcing-Stock_5.15.180-vendor_boot.img` | **Stock HyperOS 2 / 3** (`5.15.180-android13-8`) | 67,108,864 B | `fe56ffbed31395a1f59889fc2e281fc68ebef174d333fcc6a84c8dd698d66594` |
| **Enforcing** | `PitchBlack-R12.1-Unofficial-zircon-Enforcing-AOSP_5.15.194-vendor_boot.img` | **AOSP / InfinityX** (`5.15.194-android13-8`, Enforcing) | 67,108,864 B | `68c4f20e0f95e19a417db0fb20ca590da4883819dbb3040341310bad471ecbf7` |
| **Permissive** | `PitchBlack-R12.1-Unofficial-zircon-Permissive-ColorOS_5.15.194-vendor_boot.img` | **ColorOS 16.x Port** (`5.15.194-android13-8`, Permissive) | 67,108,864 B | `eb18c1c64df134290477638aa4dc71522de10d2539094b9db93ffa2e1a9a0325` |
| **Permissive** | `PitchBlack-R12.1-Unofficial-zircon-Permissive-MYUI8_Nebula_5.15.94-vendor_boot.img` | **MYUI 8 / Nebula Kernel** (`5.15.94-nebula`, Permissive) | 67,108,864 B | `1a0ada19423ac723a8169f241383cf81b35c15fddf1449744f669076c0f8d093` |

## Permanent `zircon` Bring-Up & CI Bug Fixes Included
- **Smooth 60Hz UI + Native 20:9 Theme (`patch_pbrp_source.py`, `pbrp_theme/`):**
  - Patches `gui/gui.cpp` `loopTimer()` (`500ms` drag stall -> `16.6ms`, adds idle `usleep(1000)` -> **0.0% idle CPU**).
  - Native `1080x2307` 20:9 layout + fixed `Tools` grid (`console` icon on Terminal, added `Fastbootd` & `Mount Partitions` removing blank conditional gaps) + `PR (@Thetradergod)` maintainer credits in Splash, Header & About.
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
