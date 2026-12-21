#!/usr/bin/env python3
"""
Apply zircon runtime fixes to PitchBlack Recovery (android-12.1) sources during CI:
1. gui/gui.cpp: Fix loopTimer() 500ms drag/scroll freeze and 100%-CPU busy-wait.
2. partitionmanager.cpp: Prevent Change_System_Root(false) from mounting SAR system over /system
   (which shadows recovery's /system/bin/sh with ELOOP symlink and causes 3,663x Is_Mounted spam),
   and populate tw_settings_path in Setup_Settings_Storage_Partition so .pbrps resolves cleanly.
3. partition.cpp: Keep using Decrypted_Block_Device (/dev/block/dm-*) for metadata-encrypted FBE
   even when CE is locked (Is_Decrypted == false), preventing EBUSY on raw userdata block device.
4. twrp-functions.cpp: Preserve /data mount state across check_encrypt_status() after Cancel/boot.
5. data.cpp: Force pb_mount_system_as_root=1 across persisted config loads and tune default haptics.
6. gui/action.cpp: Support dynamic max_brightness clamping and torch0/torch1 fallback.
7. system/vold: Fail fast on Gatekeeper rejection in Decrypt_User_Synth_Pass and support spblob V4.
"""
import os
import re
import sys


def patch_gui_cpp(root: str) -> None:
    p = os.path.join(root, "bootable/recovery/gui/gui.cpp")
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        txt = f.read()

    old = (
        "\t\t// This is really 2 or TW_FRAMERATE times per second\n"
        "\t\t// As long as we get events, increase the timeout so we can catch up with input\n"
        "\t\tlong timeout = got_event ? 500000000 : (1.0 / TW_FRAMERATE * 1000000000);\n\n"
        "\t\tif (diff.tv_sec || diff.tv_nsec > timeout)\n"
        "\t\t{\n"
        "\t\t\t// int32_t input_time = TWFunc::timespec_diff_ms(lastCall, curTime);\n"
        "\t\t\t// LOGINFO(\"loopTimer(): %u ms, count: %u\\n\", input_time, count);\n\n"
        "\t\t\tlastCall = curTime;\n"
        "\t\t\tinput_handler.handleDrag(); // send only drag notices if needed\n"
        "\t\t\treturn;\n"
        "\t\t}\n\n"
        "\t\t// We need to sleep some period time microseconds\n"
        "\t\t//unsigned int sleepTime = 33333 -(diff.tv_nsec / 1000);\n"
        "\t\t//usleep(sleepTime); // removed so we can scan for input\n"
        "\t\tinput_timeout_ms = 0;"
    )
    new = (
        "\t\t// zircon fix: avoid 500ms drag freeze and idle CPU spin\n"
        "\t\tconst long timeout = (long)(1000000000.0 / TW_FRAMERATE);\n\n"
        "\t\tif (diff.tv_sec || diff.tv_nsec > timeout)\n"
        "\t\t{\n"
        "\t\t\tlastCall = curTime;\n"
        "\t\t\tinput_handler.handleDrag(); // send only drag notices if needed\n"
        "\t\t\treturn;\n"
        "\t\t}\n\n"
        "\t\tif (!got_event)\n"
        "\t\t\tusleep(1000);\n"
        "\t\tinput_timeout_ms = 0;"
    )
    if old in txt:
        txt = txt.replace(old, new, 1)
        print("[PATCH OK] gui/gui.cpp (exact)")
    else:
        # Regex fallback preserving indentation
        pat = re.compile(
            r"long timeout\s*=\s*got_event\s*\?\s*500000000\s*:\s*\(1\.0\s*/\s*TW_FRAMERATE\s*\*\s*1000000000\)\s*;",
            re.M,
        )
        txt, n = pat.subn("long timeout = (long)(1000000000.0 / TW_FRAMERATE);", txt, count=1)
        assert n == 1, "Could not locate 500000000 loopTimer timeout in gui/gui.cpp"
        txt = txt.replace(
            "\t\tinput_timeout_ms = 0;\n\t} while (1);",
            "\t\tif (!got_event) usleep(1000);\n\t\tinput_timeout_ms = 0;\n\t} while (1);",
            1,
        )
        print("[PATCH OK] gui/gui.cpp (regex fallback)")

    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)


def patch_partitionmanager_cpp(root: str) -> None:
    p = os.path.join(root, "bootable/recovery/partitionmanager.cpp")
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        txt = f.read()

    pat = re.compile(r"(void\s+TWPartitionManager::Change_System_Root\s*\(\s*bool\s+(root|[a-zA-Z_]\w*)\s*\)\s*\{)")
    def _pm_repl(m):
        param = m.group(2)
        return (
            f"{m.group(1)}\n"
            f"\t// zircon fix: dynamic SAR /system must stay at /system_root so recovery /system/bin/sh never gets ELOOPed\n"
            f"\tif (!{param} && (Get_Android_Root_Path() == \"/system_root\" || TWFunc::Path_Exists(\"/system_root\"))) {{\n"
            f"\t\tLOGINFO(\"Change_System_Root: forcing {param}=true to preserve /system_root and /system/bin/sh\\n\");\n"
            f"\t\t{param} = true;\n"
            f"\t}}"
        )
    txt, n = pat.subn(_pm_repl, txt, count=1)
    assert n == 1, "Could not find TWPartitionManager::Change_System_Root in partitionmanager.cpp"

    old_settings = (
        "void TWPartitionManager::Setup_Settings_Storage_Partition(TWPartition* Part) {\n"
        "\tDataManager::SetValue(\"tw_storage_path\", Part->Storage_Path);\n"
        "}"
    )
    new_settings = (
        "void TWPartitionManager::Setup_Settings_Storage_Partition(TWPartition* Part) {\n"
        "\tDataManager::SetValue(\"tw_storage_path\", Part->Storage_Path);\n"
        "\tDataManager::SetValue(\"tw_settings_path\", Part->Storage_Path);\n"
        "}"
    )
    assert old_settings in txt, "Could not locate Setup_Settings_Storage_Partition in partitionmanager.cpp"
    txt = txt.replace(old_settings, new_settings, 1)

    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print("[PATCH OK] partitionmanager.cpp (SAR guard + tw_settings_path)")


def patch_partition_cpp(root: str) -> None:
    p = os.path.join(root, "bootable/recovery/partition.cpp")
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        txt = f.read()

    old_blk = (
        "\t} else if (Is_Decrypted && !Decrypted_Block_Device.empty()) {\n"
        "\t\tActual_Block_Device = Decrypted_Block_Device;\n"
        "\t\tif (TWFunc::Path_Exists(Decrypted_Block_Device)) {"
    )
    new_blk = (
        "\t} else if ((Is_Decrypted || !Key_Directory.empty()) && !Decrypted_Block_Device.empty()) {\n"
        "\t\t// zircon fix: keep metadata-decrypted dm-* block device while CE user 0 is still locked\n"
        "\t\tActual_Block_Device = Decrypted_Block_Device;\n"
        "\t\tif (TWFunc::Path_Exists(Decrypted_Block_Device)) {"
    )
    assert old_blk in txt, "Could not locate Decrypted_Block_Device check in partition.cpp"
    txt = txt.replace(old_blk, new_blk, 1)

    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print("[PATCH OK] partition.cpp (metadata-decrypted Find_Actual_Block_Device fix)")


def patch_twrp_functions_cpp(root: str) -> None:
    p = os.path.join(root, "bootable/recovery/twrp-functions.cpp")
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        txt = f.read()

    old_fn = (
        "int TWFunc::check_encrypt_status() {\n"
        "\tstring out;\n"
        "\tint status = 0;\n"
        "\tTWPartition *part = PartitionManager.Find_Partition_By_Path(\"/data\");\n"
        "\tif (DataManager::GetIntValue(TW_IS_DECRYPTED)) {\n"
        "\t\tif (part != NULL)\n"
        "\t\t\tpart->Mount(false);\n"
        "\t}\n"
        "\tif (TWFunc::Exec_Cmd(\"grep /data /proc/mounts | grep -q dm-\", out) == 0)\n"
        "\t\tstatus += 1;\n"
        "\tif (TWFunc::Path_Exists(\"/data/unencrypted\") || DataManager::GetIntValue(TW_IS_FBE))\n"
        "\t\tstatus += 2;\n"
        "\tif ((DataManager::GetIntValue(TW_IS_FBE) && (status == 1 || status == 3)) || (status == 3 && TWFunc::Exec_Cmd(\"grep /data /proc/mounts | grep -i f2fs\", out) == 0))\n"
        "\t\tstatus = 2;\n"
        "\tpart->UnMount(false);\n"
        "\treturn status;\n"
        "}"
    )
    new_fn = (
        "int TWFunc::check_encrypt_status() {\n"
        "\tstring out;\n"
        "\tint status = 0;\n"
        "\tTWPartition *part = PartitionManager.Find_Partition_By_Path(\"/data\");\n"
        "\tconst bool was_mounted = (part != NULL && part->Is_Mounted());\n"
        "\tif (DataManager::GetIntValue(TW_IS_DECRYPTED)) {\n"
        "\t\tif (part != NULL)\n"
        "\t\t\tpart->Mount(false);\n"
        "\t}\n"
        "\tif (TWFunc::Exec_Cmd(\"grep /data /proc/mounts | grep -q dm-\", out) == 0)\n"
        "\t\tstatus += 1;\n"
        "\tif (TWFunc::Path_Exists(\"/data/unencrypted\") || DataManager::GetIntValue(TW_IS_FBE))\n"
        "\t\tstatus += 2;\n"
        "\tif ((DataManager::GetIntValue(TW_IS_FBE) && (status == 1 || status == 3)) || (status == 3 && TWFunc::Exec_Cmd(\"grep /data /proc/mounts | grep -i f2fs\", out) == 0))\n"
        "\t\tstatus = 2;\n"
        "\tif (part != NULL && !was_mounted && !DataManager::GetIntValue(TW_IS_DECRYPTED) && part->Key_Directory.empty())\n"
        "\t\tpart->UnMount(false);\n"
        "\treturn status;\n"
        "}"
    )
    assert old_fn in txt, "Could not locate check_encrypt_status in twrp-functions.cpp"
    txt = txt.replace(old_fn, new_fn, 1)

    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print("[PATCH OK] twrp-functions.cpp (check_encrypt_status mount preservation)")


def patch_vold_decrypt(root: str) -> None:
    hh_p = os.path.join(root, "system/vold/HashPassword.h")
    with open(hh_p, "r", encoding="utf-8", errors="replace") as f:
        hh = f.read()
    old_hh = "std::string PersonalizedHashSP800(const char* label, const char* context, const char* key, const size_t key_size);"
    new_hh = (
        old_hh + "\n"
        "std::string PersonalizedHashSP800Sha512(const char* label, const char* context, const char* key, const size_t key_size);"
    )
    assert old_hh in hh, "Could not locate PersonalizedHashSP800 in HashPassword.h"
    hh = hh.replace(old_hh, new_hh, 1)
    with open(hh_p, "w", encoding="utf-8", newline="\n") as f:
        f.write(hh)

    hc_p = os.path.join(root, "system/vold/HashPassword.cpp")
    with open(hc_p, "r", encoding="utf-8", errors="replace") as f:
        hc = f.read()
    old_hc = (
        "std::string PersonalizedHashSP800(const char* label, const char* context, const char* key, const size_t key_size) {\n"
        "\tHMAC_CTX ctx;\n"
        "\tHMAC_CTX_init(&ctx);\n"
        "\tHMAC_Init_ex(&ctx, key, key_size, EVP_sha256(), NULL);\n"
        "\tunsigned int counter = 1;\n"
        "\tendianswap(&counter);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)&counter, 4);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)label, strlen(label));\n"
        "\tconst unsigned char divider = 0;\n"
        "\tHMAC_Update(&ctx, &divider, 1);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)context, strlen(context));\n"
        "\tunsigned int contextDisambiguation = strlen(context) * 8;\n"
        "\tendianswap(&contextDisambiguation);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)&contextDisambiguation, 4);\n"
        "\tunsigned int finalValue = 256;\n"
        "\tendianswap(&finalValue);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)&finalValue, 4);\n\n"
        "\tunsigned char output[SHA256_DIGEST_LENGTH];\n"
        "\tunsigned int out_size = 0;\n"
        "\tHMAC_Final(&ctx, output, &out_size);\n\n"
        "\tint index = 0;\n"
        "\tchar hex_hash[SHA256_HEX_SIZE + 1];\n"
        "\tfor(index = 0; index < SHA256_DIGEST_LENGTH; index++)\n"
        "\t\tsprintf(hex_hash + (index * 2), \"%02x\", output[index]);\n"
        "\thex_hash[SHA256_HEX_SIZE] = 0;\n"
        "\tstd::string ret = hex_hash;\n"
        "\treturn ret;\n"
        "}"
    )
    new_hc = (
        "static std::string PersonalizedHashSP800Internal(const char* label, const char* context,\n"
        "\t\tconst char* key, const size_t key_size, const EVP_MD* md) {\n"
        "\tHMAC_CTX ctx;\n"
        "\tHMAC_CTX_init(&ctx);\n"
        "\tHMAC_Init_ex(&ctx, key, key_size, md, NULL);\n"
        "\tunsigned int counter = 1;\n"
        "\tendianswap(&counter);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)&counter, 4);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)label, strlen(label));\n"
        "\tconst unsigned char divider = 0;\n"
        "\tHMAC_Update(&ctx, &divider, 1);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)context, strlen(context));\n"
        "\tunsigned int contextDisambiguation = strlen(context) * 8;\n"
        "\tendianswap(&contextDisambiguation);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)&contextDisambiguation, 4);\n"
        "\tunsigned int finalValue = 256;\n"
        "\tendianswap(&finalValue);\n"
        "\tHMAC_Update(&ctx, (const unsigned char*)&finalValue, 4);\n\n"
        "\tunsigned char output[SHA512_DIGEST_LENGTH];\n"
        "\tunsigned int out_size = 0;\n"
        "\tHMAC_Final(&ctx, output, &out_size);\n"
        "\tHMAC_CTX_cleanup(&ctx);\n\n"
        "\tint index = 0;\n"
        "\tchar hex_hash[SHA256_HEX_SIZE + 1];\n"
        "\tfor (index = 0; index < SHA256_DIGEST_LENGTH; index++)\n"
        "\t\tsprintf(hex_hash + (index * 2), \"%02x\", output[index]);\n"
        "\thex_hash[SHA256_HEX_SIZE] = 0;\n"
        "\tstd::string ret = hex_hash;\n"
        "\treturn ret;\n"
        "}\n\n"
        "std::string PersonalizedHashSP800(const char* label, const char* context, const char* key, const size_t key_size) {\n"
        "\treturn PersonalizedHashSP800Internal(label, context, key, key_size, EVP_sha256());\n"
        "}\n\n"
        "std::string PersonalizedHashSP800Sha512(const char* label, const char* context, const char* key, const size_t key_size) {\n"
        "\treturn PersonalizedHashSP800Internal(label, context, key, key_size, EVP_sha512());\n"
        "}"
    )
    assert old_hc in hc, "Could not locate PersonalizedHashSP800 in HashPassword.cpp"
    hc = hc.replace(old_hc, new_hc, 1)
    with open(hc_p, "w", encoding="utf-8", newline="\n") as f:
        f.write(hc)

    dc_p = os.path.join(root, "system/vold/Decrypt.cpp")
    with open(dc_p, "r", encoding="utf-8", errors="replace") as f:
        dc = f.read()

    old_defs = "#define SYNTHETIC_PASSWORD_VERSION_V3 3"
    new_defs = old_defs + "\n#define SYNTHETIC_PASSWORD_VERSION_V4 4"
    assert old_defs in dc, "Could not locate V3 define in Decrypt.cpp"
    dc = dc.replace(old_defs, new_defs, 1)

    old_ver_chk = (
        "\t\tif (*byteptr != SYNTHETIC_PASSWORD_VERSION_V2 && *byteptr != SYNTHETIC_PASSWORD_VERSION_V1\n"
        "\t\t\t\t&& *byteptr != SYNTHETIC_PASSWORD_VERSION_V3) {"
    )
    new_ver_chk = (
        "\t\tif (*byteptr != SYNTHETIC_PASSWORD_VERSION_V2 && *byteptr != SYNTHETIC_PASSWORD_VERSION_V1\n"
        "\t\t\t\t&& *byteptr != SYNTHETIC_PASSWORD_VERSION_V3\n"
        "\t\t\t\t&& *byteptr != SYNTHETIC_PASSWORD_VERSION_V4) {"
    )
    assert old_ver_chk in dc, "Could not locate spblob version check in Decrypt.cpp"
    dc = dc.replace(old_ver_chk, new_ver_chk, 1)

    old_branch = (
        "\t\tif (*synthetic_password_version == SYNTHETIC_PASSWORD_VERSION_V2\n"
        "\t\t\t\t|| *synthetic_password_version == SYNTHETIC_PASSWORD_VERSION_V3) {\n"
        "\t\t\tprintf(\"spblob v2 / v3\\n\");"
    )
    new_branch = (
        "\t\tif (*synthetic_password_version == SYNTHETIC_PASSWORD_VERSION_V2\n"
        "\t\t\t\t|| *synthetic_password_version == SYNTHETIC_PASSWORD_VERSION_V3\n"
        "\t\t\t\t|| *synthetic_password_version == SYNTHETIC_PASSWORD_VERSION_V4) {\n"
        "\t\t\tprintf(\"spblob v%u\\n\", *synthetic_password_version);"
    )
    assert old_branch in dc, "Could not locate spblob v2/v3 branch in Decrypt.cpp"
    dc = dc.replace(old_branch, new_branch, 1)

    old_kdf = (
        "\t\t\tif (*synthetic_password_version == SYNTHETIC_PASSWORD_VERSION_V3) {\n"
        "\t\t\t\t// V3 uses SP800 instead of SHA512\n"
        "\t\t\t\tdisk_decryption_secret_key = PersonalizedHashSP800(PERSONALIZATION_FBE_KEY, PERSONALISATION_CONTEXT, (const char*)secret_key, secret_key_real_size);\n"
        "\t\t\t} else {\n"
        "\t\t\t\tdisk_decryption_secret_key = PersonalizedHash(PERSONALIZATION_FBE_KEY, (const char*)secret_key, secret_key_real_size);\n"
        "\t\t\t}"
    )
    new_kdf = (
        "\t\t\tswitch (*synthetic_password_version) {\n"
        "\t\t\t\tcase SYNTHETIC_PASSWORD_VERSION_V4:\n"
        "\t\t\t\t\tdisk_decryption_secret_key = PersonalizedHashSP800Sha512(\n"
        "\t\t\t\t\t\t\tPERSONALIZATION_FBE_KEY, PERSONALISATION_CONTEXT,\n"
        "\t\t\t\t\t\t\t(const char*)secret_key, secret_key_real_size);\n"
        "\t\t\t\t\tbreak;\n"
        "\t\t\t\tcase SYNTHETIC_PASSWORD_VERSION_V3:\n"
        "\t\t\t\t\tdisk_decryption_secret_key = PersonalizedHashSP800(\n"
        "\t\t\t\t\t\t\tPERSONALIZATION_FBE_KEY, PERSONALISATION_CONTEXT,\n"
        "\t\t\t\t\t\t\t(const char*)secret_key, secret_key_real_size);\n"
        "\t\t\t\t\tbreak;\n"
        "\t\t\t\tdefault:\n"
        "\t\t\t\t\tdisk_decryption_secret_key = PersonalizedHash(\n"
        "\t\t\t\t\t\t\tPERSONALIZATION_FBE_KEY, (const char*)secret_key, secret_key_real_size);\n"
        "\t\t\t\t\tbreak;\n"
        "\t\t\t}"
    )
    assert old_kdf in dc, "Could not locate KDF switch in Decrypt.cpp"
    dc = dc.replace(old_kdf, new_kdf, 1)

    old_gk = (
        "\t\t\tandroid::hardware::hidl_vec<uint8_t> gk_pwd_token_hidl;\n"
        "\t\t\tGKResponse gkResponse;\n"
        "\t\t\tgk_pwd_token_hidl.setToExternal(const_cast<uint8_t *>((const uint8_t *)gk_pwd_token), SHA512_DIGEST_LENGTH);\n"
        "\t\t\tandroid::hardware::Return<void> hwRet =\n"
        "\t\t\t\tgk_device->verify(fakeUid(user_id), 0 /* challenge */,\n"
        "\t\t\t\t\t\t\t\t  pwd_handle_hidl,\n"
        "\t\t\t\t\t\t\t\t  gk_pwd_token_hidl,\n"
        "\t\t\t\t\t\t\t\t  [&gkResponse]\n"
        "\t\t\t\t\t\t\t\t\t// []\n"
        "\t\t\t\t\t\t\t\t\t(const android::hardware::gatekeeper::V1_0::GatekeeperResponse &rsp) {\n"
        "\t\t\t\t\t\t\t\t\t\t// ret = static_cast<int>(rsp.code); // propagate errors\n"
        "\t\t\t\t\t\t\t\t\t\tif (rsp.code >= android::hardware::gatekeeper::V1_0::GatekeeperStatusCode::STATUS_OK) {"
    )
    new_gk = (
        "\t\t\tandroid::hardware::hidl_vec<uint8_t> gk_pwd_token_hidl;\n"
        "\t\t\tGKResponse gkResponse;\n"
        "\t\t\tint gk_status = -1;\n"
        "\t\t\tgk_pwd_token_hidl.setToExternal(const_cast<uint8_t *>((const uint8_t *)gk_pwd_token), SHA512_DIGEST_LENGTH);\n"
        "\t\t\tandroid::hardware::Return<void> hwRet =\n"
        "\t\t\t\tgk_device->verify(fakeUid(user_id), 0 /* challenge */,\n"
        "\t\t\t\t\t\t\t\t  pwd_handle_hidl,\n"
        "\t\t\t\t\t\t\t\t  gk_pwd_token_hidl,\n"
        "\t\t\t\t\t\t\t\t  [&gkResponse, &gk_status]\n"
        "\t\t\t\t\t\t\t\t\t(const android::hardware::gatekeeper::V1_0::GatekeeperResponse &rsp) {\n"
        "\t\t\t\t\t\t\t\t\t\tgk_status = static_cast<int>(rsp.code);\n"
        "\t\t\t\t\t\t\t\t\t\tif (rsp.code >= android::hardware::gatekeeper::V1_0::GatekeeperStatusCode::STATUS_OK) {"
    )
    assert old_gk in dc, "Could not locate gatekeeper verify block in Decrypt.cpp"
    dc = dc.replace(old_gk, new_gk, 1)

    old_gk_ret = (
        "\t\t\tif (!hwRet.isOk()) {\n"
        "\t\t\t\tprintf(\"gatekeeper verification failed\\n\");\n"
        "\t\t\t\treturn Free_Return(retval, weaver_key, &pwd);\n"
        "\t\t\t}"
    )
    new_gk_ret = (
        "\t\t\tif (!hwRet.isOk() || gk_status < 0) {\n"
        "\t\t\t\tprintf(\"gatekeeper verification failed (status=%d)\\n\", gk_status);\n"
        "\t\t\t\treturn Free_Return(retval, weaver_key, &pwd);\n"
        "\t\t\t}"
    )
    assert old_gk_ret in dc, "Could not locate gatekeeper hwRet check in Decrypt.cpp"
    dc = dc.replace(old_gk_ret, new_gk_ret, 1)

    with open(dc_p, "w", encoding="utf-8", newline="\n") as f:
        f.write(dc)
    print("[PATCH OK] system/vold (spblob v4 + clean gatekeeper failure handling)")


def patch_data_cpp(root: str) -> None:
    p = os.path.join(root, "bootable/recovery/data.cpp")
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        txt = f.read()

    # Keep default haptics crisp so taps never stall
    txt = txt.replace('mPersist.SetValue("tw_button_vibrate", "80");', 'mPersist.SetValue("tw_button_vibrate", "40");')
    txt = txt.replace('mPersist.SetValue("tw_action_vibrate", "160");', 'mPersist.SetValue("tw_action_vibrate", "80");')

    # Force pb_mount_system_as_root=1 after loading persisted values so stale /persist/.pbrps never breaks /system
    n_loads = txt.count("mPersist.LoadValues();")
    assert n_loads >= 1, "Could not find mPersist.LoadValues() in data.cpp"
    txt = txt.replace(
        "mPersist.LoadValues();",
        "mPersist.LoadValues();\n\tmPersist.SetValue(\"pb_mount_system_as_root\", \"1\");",
    )

    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print(f"[PATCH OK] data.cpp (mPersist.LoadValues guards={n_loads})")


def patch_action_cpp(root: str) -> None:
    p = os.path.join(root, "bootable/recovery/gui/action.cpp")
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        txt = f.read()

    # Clamp br_value against max_brightness right before writing flashpath (preserves pb_torch_on & pb_flashlight_theme_support)
    write_stmt = 'TWFunc::write_to_file(flashpath, std::to_string(br_value));'
    clamp_stmt = (
        '{\n'
        '\t\t\t\tstd::string max_path = flashpath;\n'
        '\t\t\t\tsize_t slash = max_path.rfind(\'/\');\n'
        '\t\t\t\tif (slash != std::string::npos) max_path = max_path.substr(0, slash + 1) + "max_brightness";\n'
        '\t\t\t\tstd::string max_str;\n'
        '\t\t\t\tint max_val = 255;\n'
        '\t\t\t\tif (TWFunc::Path_Exists(max_path) && TWFunc::read_file(max_path, max_str) == 0 && atoi(max_str.c_str()) > 0)\n'
        '\t\t\t\t\tmax_val = atoi(max_str.c_str());\n'
        '\t\t\t\tif (br_value <= 0) br_value = max_val;\n'
        '\t\t\t\tif (max_val != 255)\n'
        '\t\t\t\t\tbr_value = std::max(1, (br_value * max_val + 127) / 255);\n'
        '\t\t\t\tif (br_value > max_val) br_value = max_val;\n'
        '\t\t\t}\n'
        '\t\t\tLOGINFO("Flashlight: Clamped value \'%d\'\\n", br_value);\n'
        '\t\t\tTWFunc::write_to_file(flashpath, std::to_string(br_value));'
    )
    assert write_stmt in txt, "Could not find flashlight write_to_file in gui/action.cpp"
    txt = txt.replace(write_stmt, clamp_stmt, 1)

    # Also add zircon_torch1 fallback if PB_TORCH_PATH doesn't exist
    custom_stmt = 'flashpath = PB_TORCH_PATH;'
    custom_fallback = (
        'flashpath = PB_TORCH_PATH;\n'
        '\tif (!TWFunc::Path_Exists(flashpath) && TWFunc::Path_Exists("/sys/class/leds/zircon_torch1"))\n'
        '\t\tflashpath = "/sys/class/leds/zircon_torch1";'
    )
    assert custom_stmt in txt, "Could not find flashpath = PB_TORCH_PATH; in gui/action.cpp"
    txt = txt.replace(custom_stmt, custom_fallback, 1)

    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print("[PATCH OK] gui/action.cpp (flashlight clamp + zircon_torch1 fallback)")


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <pbrp_repo_root>")
        return 1
    root = sys.argv[1]
    patch_gui_cpp(root)
    patch_partitionmanager_cpp(root)
    patch_partition_cpp(root)
    patch_twrp_functions_cpp(root)
    patch_data_cpp(root)
    patch_action_cpp(root)
    patch_vold_decrypt(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
