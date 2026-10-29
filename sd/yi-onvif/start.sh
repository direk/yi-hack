#!/bin/sh
set -eu
BASE=/tmp/hd1/yi-onvif
[ -f "$BASE/etc/onvif.conf" ] || { echo 'Wrong SD location'; exit 1; }
awk -F= '$1=="password" && $2!="" && $2!="CHANGE_ME" {ok=1} END {exit !ok}' "$BASE/etc/onvif.conf" || { echo "Run sh $BASE/setup.sh first"; exit 1; }
for f in /tmp/yi-onvif-http.pid /tmp/yi-onvif-wsd.pid /tmp/yi-native-normalize.pid /tmp/yi-native-rtsp.pid; do
    if [ -f "$f" ] && kill -0 "$(cat "$f")" 2>/dev/null; then
        echo "A PID from $f is running; run stop.sh or inspect it first."; exit 1
    fi
done
IFACE=$(awk '$2=="00000000" {print $1;exit}' /proc/net/route)
[ -n "$IFACE" ] || IFACE=ra0
cat "$BASE/etc/onvif.conf" > /tmp/yi-onvif.conf
printf '\nifs=%s\n' "$IFACE" >> /tmp/yi-onvif.conf
chmod 600 /tmp/yi-onvif.conf
"$BASE/bin/lighttpd" -tt -f "$BASE/etc/lighttpd.conf"
FIFO=/tmp/yi-normalized.h264
if [ -e "$FIFO" ] && [ ! -p "$FIFO" ]; then
    echo 'Unexpected non-FIFO at stream path'; exit 1
fi
[ -p "$FIFO" ] || mkfifo "$FIFO"
"$BASE/bin/yi_h264_server" "$FIFO" 28554 > /tmp/yi-native-rtsp.log 2>&1 &
SERVER_PID=$!
echo "$SERVER_PID" > /tmp/yi-native-rtsp.pid
sleep 1
kill -0 "$SERVER_PID" 2>/dev/null || { echo 'RTSP server failed'; exit 1; }
"$BASE/bin/yi_normalize" rtsp://127.0.0.1:554/ch0_0.h264 "$FIFO" > /tmp/yi-native-normalize.log 2>&1 &
NORMALIZE_PID=$!
echo "$NORMALIZE_PID" > /tmp/yi-native-normalize.pid
sleep 1
kill -0 "$NORMALIZE_PID" 2>/dev/null || { echo 'H264 normalizer failed'; exit 1; }
"$BASE/bin/lighttpd" -D -f "$BASE/etc/lighttpd.conf" > /tmp/yi-onvif-http-console.log 2>&1 &
HTTP_PID=$!
sleep 1
kill -0 "$HTTP_PID" 2>/dev/null || { echo 'HTTP failed. Run diag.sh'; exit 1; }
"$BASE/bin/wsd_simple_server" -f -i "$IFACE" -x 'http://%s:8080/onvif/device_service' -m Yi-Ants-22CN -n Xiaomi -p /tmp/yi-onvif-wsd.pid -t "$BASE/etc/wsd" > /tmp/yi-onvif-wsd-console.log 2>&1 &
WSD_PID=$!
sleep 2
if ! kill -0 "$WSD_PID" 2>/dev/null; then
    echo 'Discovery failed; HTTP may still work for manual adoption. Run diag.sh.'; exit 1
fi
echo 'Started. ONVIF: http://CAMERA_IP:8080/onvif/device_service'
echo 'Enable Discover Third-Party Cameras in Protect. Login: admin and your chosen password.'
echo 'Video only, normalized H264 stream copy. All processing runs on camera.'
