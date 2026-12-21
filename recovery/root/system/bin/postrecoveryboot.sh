#!/system/bin/sh
# Post-recoveryboot haptic safety trigger for zircon (PBRP)

for dev in 0-005a 1-005a; do
    base="/sys/bus/i2c/drivers/awinic_haptic/${dev}"
    if [ -d "$base" ] && [ -e "$base/custom_wave" ]; then
        chown root root "$base/custom_wave" 2>/dev/null || true
        chmod 0640 "$base/custom_wave" 2>/dev/null || true
    fi
done

setprop zircon.postinit.vibrator 1
exit 0
