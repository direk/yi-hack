#!/bin/sh
date -u
uname -a
cat /proc/meminfo
for f in /tmp/yi-native-normalize-health.json /tmp/yi-native-rtsp-health.json; do
    if [ -f "$f" ]; then echo "$f"; cat "$f"; fi
done
for f in /tmp/yi-native-normalize.log /tmp/yi-native-rtsp.log /tmp/yi-onvif-filter.log /tmp/yi-onvif-http-console.log /tmp/yi-onvif-http-error.log /tmp/yi-onvif-wsd-console.log /tmp/yi-onvif-wsd_simple_server.log /tmp/yi-onvif-onvif_simple_server.log; do
    if [ -f "$f" ]; then echo "$f"; tail -n 25 "$f"; fi
done
