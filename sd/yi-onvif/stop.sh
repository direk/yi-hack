#!/bin/sh
for f in /tmp/yi-onvif-wsd.pid /tmp/yi-onvif-http.pid /tmp/yi-onvif-filter.pid /tmp/yi-native-normalize.pid /tmp/yi-native-rtsp.pid; do
    [ -f "$f" ] || continue
    PID=$(cat "$f")
    case "$PID" in ''|*[!0-9]*) echo "Invalid PID in $f"; continue;; esac
    if [ -r "/proc/$PID/cmdline" ]; then
        CMD=$(tr '\000' ' ' < "/proc/$PID/cmdline")
        case "$CMD" in /tmp/hd1/yi-onvif/bin/*) kill "$PID" 2>/dev/null;; *) echo "PID $PID belongs to another program; skipped";; esac
    fi
done
echo 'Stop requested. Existing RTSP and fritz-smh are untouched.'
