#!/bin/sh
set -eu
BASE=/tmp/hd1/yi-onvif
[ -f "$BASE/etc/onvif.conf" ] || { echo "Extract yi-onvif into the root of the SD card."; exit 1; }
printf 'New ONVIF password for admin (8+ characters, letters/digits/@_.!-): '
trap 'stty echo 2>/dev/null || true' EXIT HUP INT TERM
stty -echo
IFS= read -r PASS
stty echo
printf '\n'
case "$PASS" in ''|*[!a-zA-Z0-9@_.!-]*) echo 'Unsupported password characters.'; exit 1;; esac
[ "${#PASS}" -ge 8 ] || { echo 'Use at least 8 characters.'; exit 1; }
awk -v p="$PASS" '/^password=/ {$0="password="p} {print}' "$BASE/etc/onvif.conf" > "$BASE/etc/onvif.conf.new"
mv "$BASE/etc/onvif.conf.new" "$BASE/etc/onvif.conf"
if [ -f /tmp/yi-onvif.conf ]; then
    awk -v p="$PASS" '/^password=/ {$0="password="p} {print}' /tmp/yi-onvif.conf > /tmp/yi-onvif.conf.new
    chmod 600 /tmp/yi-onvif.conf.new
    mv /tmp/yi-onvif.conf.new /tmp/yi-onvif.conf
fi
unset PASS
echo 'Password saved on SD and applied to active ONVIF if running. Login: admin.'
