#!/system/bin/sh
# Post-init haptic lock & vibrator HAL trigger for zircon (PBRP / TWRP / OrangeFox)

for dev in 0-005a 1-005a; do
    base="/sys/bus/i2c/drivers/awinic_haptic/${dev}"
    if [ -d "$base" ]; then
        if [ -e "$base/custom_wave" ]; then
            chown root root "$base/custom_wave" 2>/dev/null || true
            chmod 0640 "$base/custom_wave" 2>/dev/null || true
        fi
        for f in activate duration index state gain; do
            if [ -e "$base/$f" ]; then
                chown system system "$base/$f" 2>/dev/null || true
                chmod 0664 "$base/$f" 2>/dev/null || true
            fi
        done
    fi
done

for torch in zircon_torch0 zircon_torch1; do
    if [ -e "/sys/class/leds/${torch}/brightness" ]; then
        chown system system "/sys/class/leds/${torch}/brightness" 2>/dev/null || true
        chmod 0664 "/sys/class/leds/${torch}/brightness" 2>/dev/null || true
    fi
done

# Ensure CPUfreq schedutil ramps quickly during recovery UI/renders instead of staying throttled
for policy in /sys/devices/system/cpu/cpufreq/policy*; do
    if [ -d "$policy" ]; then
        if [ -w "$policy/scaling_governor" ] && grep -qw schedutil "$policy/scaling_available_governors" 2>/dev/null; then
            echo schedutil > "$policy/scaling_governor" 2>/dev/null || true
        fi
        for rate in "$policy/schedutil/up_rate_limit_us" "$policy/schedutil/down_rate_limit_us"; do
            [ -w "$rate" ] && echo 500 > "$rate" 2>/dev/null || true
        done
        if [ -w "$policy/schedutil/rate_limit_us" ]; then
            echo 500 > "$policy/schedutil/rate_limit_us" 2>/dev/null || true
        fi
    fi
done

setprop zircon.postinit.vibrator 1
echo "runatboot: zircon haptics, torch, and cpufreq tuning applied" > /dev/kmsg 2>/dev/null || true
exit 0
