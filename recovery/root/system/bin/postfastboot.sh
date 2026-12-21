#!/system/bin/sh
# Post-fastbootd bring-up script for zircon (mt6886)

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

echo "postfastboot: awinic_haptic permissions locked and vibratorready" > /dev/kmsg 2>/dev/null || true
exit 0
