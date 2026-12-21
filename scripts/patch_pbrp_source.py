#!/usr/bin/env python3
"""
Apply zircon runtime fixes to PitchBlack Recovery (android-12.1) sources during CI:
1. gui/gui.cpp: Fix loopTimer() 500ms drag/scroll freeze and 100%-CPU busy-wait.
2. partitionmanager.cpp: Prevent Change_System_Root(false) from mounting SAR system over /system
   (which shadows recovery's /system/bin/sh with ELOOP symlink and causes 3,663x Is_Mounted spam).
3. data.cpp: Force pb_mount_system_as_root=1 across persisted config loads and tune default haptics.
4. gui/action.cpp: Support dynamic max_brightness clamping and torch0/torch1 fallback.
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

    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print("[PATCH OK] partitionmanager.cpp")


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
    patch_data_cpp(root)
    patch_action_cpp(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
