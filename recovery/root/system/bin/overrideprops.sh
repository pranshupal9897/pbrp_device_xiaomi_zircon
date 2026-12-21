#!/system/bin/sh
export PATH=/sbin:/system/bin

resetprop ro.build.date.utc 0000000000
resetprop ro.system.build.date.utc 0000000000
resetprop ro.system_ext.build.date.utc 0000000000
resetprop ro.vendor.build.date.utc 0000000000
resetprop ro.odm.build.date.utc 0000000000
resetprop ro.product.build.date.utc 0000000000

read_prop() {
    grep -m1 "^$1=" "$2" 2>/dev/null | cut -d= -f2- | tr -d '\r'
}

mount_ro() {
    mount -t erofs -o ro "$1" "$2" 2>/dev/null || \
    mount -t ext4 -o ro "$1" "$2" 2>/dev/null || \
    mount -o ro "$1" "$2" 2>/dev/null
}

slot=$(getprop ro.boot.slot_suffix)
sys_part="system${slot}"
ven_part="vendor${slot}"
sys_dev="/dev/block/mapper/${sys_part}"
ven_dev="/dev/block/mapper/${ven_part}"

i=0
while [ ! -b /dev/block/by-name/super ] && [ "$i" -lt 20 ]; do
    sleep 0.2
    i=$((i + 1))
done

mapped_sys=0
if [ ! -b "$sys_dev" ]; then
    lptools map "$sys_part" >/dev/null 2>&1 && mapped_sys=1
    i=0
    while [ ! -b "$sys_dev" ] && [ "$i" -lt 10 ]; do
        sleep 0.1
        i=$((i + 1))
    done
fi

os_rel=""
os_patch=""
ven_patch=""
if [ -b "$sys_dev" ]; then
    mkdir -p /tmp/_prep_sys
    if mount_ro "$sys_dev" /tmp/_prep_sys; then
        for f in /tmp/_prep_sys/system/build.prop /tmp/_prep_sys/build.prop /tmp/_prep_sys/my_manifest/build.prop /tmp/_prep_sys/my_product/build.prop; do
            if [ -f "$f" ]; then
                [ -z "$os_rel" ] && os_rel=$(read_prop ro.build.version.release "$f")
                [ -z "$os_rel" ] && os_rel=$(read_prop ro.system.build.version.release "$f")
                [ -z "$os_patch" ] && os_patch=$(read_prop ro.build.version.security_patch "$f")
                [ -z "$ven_patch" ] && ven_patch=$(read_prop ro.vendor.build.security_patch "$f")
            fi
        done
        umount /tmp/_prep_sys 2>/dev/null
    fi
    rmdir /tmp/_prep_sys 2>/dev/null
    [ "$mapped_sys" -eq 1 ] && lptools unmap "$sys_part" >/dev/null 2>&1
fi

mapped_ven=0
if [ ! -b "$ven_dev" ]; then
    lptools map "$ven_part" >/dev/null 2>&1 && mapped_ven=1
    i=0
    while [ ! -b "$ven_dev" ] && [ "$i" -lt 10 ]; do
        sleep 0.1
        i=$((i + 1))
    done
fi

if [ -b "$ven_dev" ]; then
    mkdir -p /tmp/_prep_ven
    if mount_ro "$ven_dev" /tmp/_prep_ven; then
        if [ -f /tmp/_prep_ven/build.prop ]; then
            vp=$(read_prop ro.vendor.build.security_patch /tmp/_prep_ven/build.prop)
            [ -n "$vp" ] && ven_patch="$vp"
            [ -z "$os_rel" ] && os_rel=$(read_prop ro.build.recovery.version.release /tmp/_prep_ven/build.prop)
        fi
        umount /tmp/_prep_ven 2>/dev/null
    fi
    rmdir /tmp/_prep_ven 2>/dev/null
    [ "$mapped_ven" -eq 1 ] && lptools unmap "$ven_part" >/dev/null 2>&1
fi

[ -n "$os_rel" ] && resetprop ro.build.version.release "$os_rel"
[ -n "$os_rel" ] && resetprop ro.build.version.release_or_codename "$os_rel"
[ -n "$os_patch" ] && resetprop ro.build.version.security_patch "$os_patch"
if [ -n "$ven_patch" ]; then
    resetprop ro.vendor.build.security_patch "$ven_patch"
elif [ -n "$os_patch" ]; then
    resetprop ro.vendor.build.security_patch "$os_patch"
fi

echo "overrideprops: rel=$os_rel patch=$os_patch ven_patch=$ven_patch" > /dev/kmsg 2>/dev/null
setprop crypto.ready 1
exit 0
