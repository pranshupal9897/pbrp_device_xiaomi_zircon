"""Generalized PitchBlack R12.1 vendor_boot repacker for Xiaomi zircon (mt6886).

Takes the compiled PitchBlack CI vendor_boot (which already carries all 4 C++ fixes:
gui.cpp 60Hz/smooth drag, partitionmanager.cpp SAR lock, data.cpp sane defaults,
gui/action.cpp max_brightness torch + zircon_torch1), injects our verified native
20:9 (1080x2307) pbrp_theme XMLs, adds mkfs.f2fs symlink, and merges each ROM's
kernel modules (+ torch/haptic .ko), dtb, cmdline, and first_stage_ramdisk.
"""

import hashlib
import pathlib
import re
import shutil
import struct
import sys
import xml.etree.ElementTree as ET

sys.path.append(str(pathlib.Path(__file__).resolve().parent))
import build_zircon_ofox_vb as vb

CI4_VB = pathlib.Path(r"E:\_pbrp_ci4_out\PitchBlack-android-12.1-zircon-vendor_boot\PitchBlack-Unofficial-zircon-20261221-vendor_boot.img")
DT_ROOT = pathlib.Path(r"D:\zircon\pbrp_device_xiaomi_zircon\recovery\root")
THEME_DIR = pathlib.Path(r"D:\zircon\pbrp_device_xiaomi_zircon\pbrp_theme")
OUT_DIR = pathlib.Path(r"E:\_pbrp_ci4_out\repacked")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def build_pbrp_variant(name: str, rom_vb_path: pathlib.Path, mods_dir: pathlib.Path | None, out_path: pathlib.Path) -> str:
    print(f"\n================ PBRP {name} ================")
    r_vb = vb.unpack_vb(rom_vb_path.read_bytes())
    p_vb = vb.unpack_vb(CI4_VB.read_bytes())

    rom_names = {x['name'] for x in r_vb['items']}
    rom_takes = {
        'adb_keys', 'null', 'plat_service_contexts', 'product_service_contexts',
        'system_ext_service_contexts', 'vendor_service_contexts', 'linkerconfig/ld.config.txt',
    } & rom_names

    def is_rom_take(nm: str) -> bool:
        return (
            nm == 'lib/modules' or nm.startswith('lib/modules/')
            or nm == 'first_stage_ramdisk' or nm.startswith('first_stage_ramdisk/')
            or nm == 'system_dlkm' or nm.startswith('system_dlkm/')
            or nm == 'bootstrap-apex' or nm.startswith('bootstrap-apex/')
            or nm in rom_takes
        )

    by_name: dict[str, dict] = {}
    for it in r_vb['items']:
        if is_rom_take(it['name']):
            ent = dict(it)
            if ent['name'].startswith('first_stage_ramdisk/fstab.'):
                txt = ent['data'].decode('utf-8', 'replace')
                txt = re.sub(r',avb_keys=[^,\s]+', '', txt)
                txt = re.sub(r',avb=[^,\s]+', '', txt)
                txt = re.sub(r',avb\b', '', txt)
                ent['data'] = txt.encode('utf-8')
            by_name[ent['name']] = ent

    for it in p_vb['items']:
        nm = it['name']
        if nm in by_name:
            continue
        if nm == 'lib/modules' or nm.startswith('lib/modules/'):
            continue
        if nm == 'first_stage_ramdisk' or nm.startswith('first_stage_ramdisk/'):
            continue
        if nm == 'vendor/lib/modules/1.1/haptic.ko':
            continue
        by_name[nm] = dict(it)

    # Overlay verified 20:9 custom PBRP theme XMLs (preserve fonts/ & languages/ from CI4)
    for xml_name in ['ui.xml', 'portrait.xml', 'extras.xml', 'splash.xml']:
        src_p = THEME_DIR / xml_name
        raw = src_p.read_bytes().replace(b'\r\n', b'\n')
        txt = raw.decode('utf-8')
        clean_xml = '\n'.join(l for l in txt.splitlines() if not l.strip().startswith('<description>') and not l.strip().startswith('<?xml'))
        ET.fromstring(f'<root>{clean_xml}</root>')
        cpio_name = f'twres/{xml_name}'
        ent = dict(by_name.get(cpio_name, {
            'name': cpio_name, 'mode': 0o100644, 'uid': 0, 'gid': 0,
            'nlink': 1, 'mtime': 0, 'devmaj': 0, 'devmin': 0, 'rdevmaj': 0, 'rdevmin': 0,
        }))
        ent['data'] = raw
        by_name[cpio_name] = ent

    img_dir = THEME_DIR / 'images'
    if img_dir.exists():
        for png in sorted(img_dir.glob('*.png')):
            cp_name = f'twres/images/{png.name}'
            by_name[cp_name] = {
                'name': cp_name, 'mode': 0o100644, 'uid': 0, 'gid': 0,
                'nlink': 1, 'mtime': 0, 'devmaj': 0, 'devmin': 0, 'rdevmaj': 0, 'rdevmin': 0,
                'data': png.read_bytes(),
            }

    by_name.pop('twres/pbrp_theme', None)

    # Ensure LF line endings and exact executable modes on key DT overlays & mkfs.f2fs symlink
    for rel in ['miteelog.rc', 'tee-supplicant.rc', 'init.recovery.mt6886.rc', 'init.recovery.usb.rc', 'system/bin/overrideprops.sh', 'system/bin/postfastboot.sh']:
        src_p = DT_ROOT / rel
        if src_p.exists() and rel in by_name:
            by_name[rel]['data'] = src_p.read_bytes().replace(b'\r\n', b'\n')
            if rel.endswith('.sh'):
                by_name[rel]['mode'] = 0o100755
            elif rel.endswith('.rc') and '/' not in rel:
                by_name[rel]['mode'] = 0o100750

    by_name['system/bin/mkfs.f2fs'] = {
        'name': 'system/bin/mkfs.f2fs', 'mode': 0o120777, 'uid': 0, 'gid': 0,
        'nlink': 1, 'mtime': 0, 'devmaj': 0, 'devmin': 0,
        'rdevmaj': 0, 'rdevmin': 0, 'data': b'/system/bin/make_f2fs',
    }

    sample_ko = next((v['data'] for k, v in by_name.items() if k.startswith('lib/modules/') and k.endswith('.ko')), b'')
    target_vermagic, _ = vb.extract_modinfo(sample_ko)
    assert target_vermagic, 'Could not detect target kernel vermagic'
    print('Target kernel vermagic:', target_vermagic)
    print('Target cmdline:', r_vb['cmdline'].split(b'\x00', 1)[0].decode('utf-8', 'replace'))

    injected_mods = []
    if mods_dir and mods_dir.exists():
        injected_mods = vb.inject_extra_modules(by_name, mods_dir, target_vermagic)
        print('Injected matching modules:', injected_mods)

    for nm in list(by_name):
        parts = nm.split('/')
        for i in range(1, len(parts)):
            par = '/'.join(parts[:i])
            if par not in by_name:
                by_name[par] = {
                    'name': par, 'mode': 0o040755, 'uid': 0, 'gid': 0,
                    'nlink': 2, 'mtime': 0, 'devmaj': 0, 'devmin': 0,
                    'rdevmaj': 0, 'rdevmin': 0, 'data': b'',
                }

    merged = sorted(
        by_name.values(),
        key=lambda x: (x['name'].count('/'), 0 if (x['mode'] & 0o170000) == 0o040000 else 1, x['name']),
    )
    raw_cpio = vb.write_cpio_list(merged)
    ram_lz4 = vb.compress_lz4_legacy(raw_cpio)
    pg = r_vb['page_sz']
    hdr_sz = r_vb['hdr_sz']
    dtb = r_vb['dtb']
    r_sz = len(ram_lz4)
    dtb_sz = len(dtb)
    vr_tbl_sz = 108
    align = lambda sz: ((sz + pg - 1) // pg) * pg
    total_used = align(hdr_sz) + align(r_sz) + align(dtb_sz) + align(vr_tbl_sz)
    print(f'Merged CPIO: {len(merged)} | LZ4_legacy: {r_sz:,d} B | Total used: {total_used:,d} / {vb.PART_SIZE:,d} B')
    assert total_used <= vb.PART_SIZE, f'Image exceeds 64 MiB: {total_used}'

    out_img = bytearray(vb.PART_SIZE)
    struct.pack_into(
        '<8sIIIII2048sI16sIIQIIII', out_img, 0,
        b'VNDRBOOT', 4, pg, r_vb['k_addr'], r_vb['r_addr'], r_sz,
        r_vb['cmdline'], r_vb['tags_addr'], r_vb['name'], hdr_sz,
        dtb_sz, r_vb['dtb_addr'], vr_tbl_sz, 1, 108, 0,
    )
    ram_off = align(hdr_sz)
    dtb_off = ram_off + align(r_sz)
    tbl_off = dtb_off + align(dtb_sz)
    out_img[ram_off:ram_off + r_sz] = ram_lz4
    out_img[dtb_off:dtb_off + dtb_sz] = dtb
    struct.pack_into('<III32s16I', out_img, tbl_off, r_sz, 0, 1, b'\x00' * 32, *([0] * 16))
    out_path.write_bytes(out_img)

    # Strict roundtrip checks
    chk = vb.unpack_vb(bytes(out_img))
    c_map = {x['name']: x['data'] for x in chk['items']}
    assert b'resolution width="1080" height="2307"' in c_map['twres/ui.xml']
    assert b'PitchBlack Recovery Project' in c_map['twres/ui.xml']
    assert b'PR (@Thetradergod)' in c_map['twres/splash.xml']
    assert b'PR (@Thetradergod)' in c_map['twres/portrait.xml']
    assert b'PR (@Thetradergod)' in c_map['twres/extras.xml']
    assert b'<page name="special_setting">' in c_map['twres/extras.xml']
    assert b'<page name="select_language">' in c_map['twres/portrait.xml']
    assert b'tw_mount_system_ro' not in c_map['twres/portrait.xml'] or b'Mount System As Root' not in c_map['twres/portrait.xml']
    assert struct.pack('<I', 500000000) not in c_map['system/bin/recovery']
    for mod in injected_mods:
        assert ('lib/modules/' + mod) in c_map
        vm, _ = vb.extract_modinfo(c_map['lib/modules/' + mod])
        assert vb.is_vermagic_compatible(vm, target_vermagic)
    for ctx_nm in ('plat_property_contexts', 'vendor_property_contexts', 'system_ext_property_contexts', 'vendor_file_contexts'):
        ctx_txt = c_map.get(ctx_nm, b'').decode('utf-8', 'replace')
        missing_types = [t for t in sorted(set(re.findall(r'u:object_r:([a-zA-Z0-9_]+):s0', ctx_txt))) if t.encode('ascii') not in c_map['sepolicy']]
        assert not missing_types, f'{ctx_nm} references SELinux types absent from sepolicy: {missing_types[:10]}'
    for req_mod in ('lib/modules/flashlight.ko', 'lib/modules/zircon_lm3644.ko', 'lib/modules/haptic.ko'):
        assert req_mod in c_map, f'Missing required module {req_mod}'
    assert 'twres/images/fastbootd_tool.png' in c_map and 'twres/images/mount_tool.png' in c_map
    assert b'name="su"' in c_map['twres/ui.xml'] and b'<icon resource="su"/>' in c_map['twres/extras.xml']
    sha = hashlib.sha256(out_img).hexdigest()
    print(f'ROUNDTRIP VERIFIED! {out_path.name} SHA256={sha}')
    return sha


if __name__ == "__main__":
    variants = [
        ("HyperOS1_5.15.123", pathlib.Path(r"D:\zircon\rom\hyper custmize rom\HyperOs_1.0_rebornZircon_bug\images\vendor_boot.img"), pathlib.Path(r"E:\_hyper1_audit\extracted_files\vendor_dlkm_a\lib\modules"), OUT_DIR / "PitchBlack-R12.1-Unofficial-zircon-HyperOS1_5.15.123-vendor_boot.img"),
        ("ColorOS_5.15.194", pathlib.Path(r"D:\zircon\rom\ColorOS16.1-14122026-zircon\images\vendor_boot.img"), pathlib.Path(r"E:\_coloros_dlkm\ext_cos\vendor_dlkm_a\lib\modules"), OUT_DIR / "PitchBlack-R12.1-Unofficial-zircon-ColorOS_5.15.194-vendor_boot.img"),
        ("Stock_5.15.180", pathlib.Path(r"D:\zircon\PitchBlack_zircon\PitchBlack-R12.1-Unofficial-zircon-Stock_5.15.180-vendor_boot.img"), pathlib.Path(r"C:\Users\EMO\.gemini\antigravity\brain\3d1c1f0d-b404-4595-b827-858d92b15a1f\scratch\inf_v5\mods"), OUT_DIR / "PitchBlack-R12.1-Unofficial-zircon-Stock_5.15.180-vendor_boot.img"),
        ("MYUI8_Nebula_5.15.94", pathlib.Path(r"D:\zircon\OrangeFox_R12_zircon\backup_MYUI8_v6.0_vendor_boot.img"), pathlib.Path(r"C:\Users\EMO\.gemini\antigravity\brain\3d1c1f0d-b404-4595-b827-858d92b15a1f\scratch\live_fixes\mods"), OUT_DIR / "PitchBlack-R12.1-Unofficial-zircon-MYUI8_Nebula_5.15.94-vendor_boot.img"),
        ("generic_5.15.104", CI4_VB, None, OUT_DIR / "PitchBlack-R12.1-Unofficial-zircon-generic_5.15.104-vendor_boot.img"),
    ]

    sums = []
    for name, rom_vb, mods_dir, out_p in variants:
        sha = build_pbrp_variant(name, rom_vb, mods_dir, out_p)
        sums.append(f"{sha}  {out_p.name}")
    (OUT_DIR / "sha256sums.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print("\n=== ALL PBRP CI4 REPACKED SHA256 ===")
    print((OUT_DIR / "sha256sums.txt").read_text(encoding="utf-8"))
