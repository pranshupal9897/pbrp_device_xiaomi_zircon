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

setprop zircon.postinit.vibrator 1
echo "runatboot: zircon haptics and torch permissions applied" > /dev/kmsg 2>/dev/null || true
exit 0
