#!/bin/sh
PIDS=
for f in /tmp/yi-onvif-wsd.pid /tmp/yi-onvif-http.pid /tmp/yi-onvif-filter.pid /tmp/yi-native-normalize.pid /tmp/yi-native-rtsp.pid; do
    [ -f "$f" ] || continue
    PID=$(cat "$f")
    case "$PID" in ''|*[!0-9]*) echo "Invalid PID in $f"; continue;; esac
    if [ -r "/proc/$PID/cmdline" ]; then
        CMD=$(tr '\000' ' ' 2>/dev/null < "/proc/$PID/cmdline") || continue
        case "$CMD" in /tmp/hd1/yi-onvif/bin/*) kill "$PID" 2>/dev/null; PIDS="$PIDS $PID";; *) echo "PID $PID belongs to another program; skipped";; esac
    fi
done
for attempt in 1 2 3 4 5 6; do
    RUNNING=0
    for PID in $PIDS; do
        [ -r "/proc/$PID/cmdline" ] || continue
        CMD=$(tr '\000' ' ' 2>/dev/null < "/proc/$PID/cmdline") || continue
        case "$CMD" in /tmp/hd1/yi-onvif/bin/*) RUNNING=1;; esac
    done
    [ "$RUNNING" -eq 1 ] || break
    sleep 1
done
for PID in $PIDS; do
    [ -r "/proc/$PID/cmdline" ] || continue
    CMD=$(tr '\000' ' ' 2>/dev/null < "/proc/$PID/cmdline") || continue
    case "$CMD" in /tmp/hd1/yi-onvif/bin/*) echo "Still running: $PID; inspect before restarting."; exit 1;; esac
done
echo 'Stopped. Original RTSP and fritz-smh are untouched.'
