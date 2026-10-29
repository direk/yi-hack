from pathlib import Path
import shutil, subprocess, hashlib, json, zipfile

root=Path(__file__).resolve().parent
pkg=root/'package/yi-onvif'
src=root/'source'

def write(name, text, executable=False):
    p=pkg/name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if executable: p.chmod(0o755)

write('etc/onvif.conf', '''# Experimental profile: confirm resolution and fps against your RTSP stream.
model=Yi-Ants-22CN
manufacturer=Xiaomi
firmware_ver=yi22cn-onvif-test3
hardware_id=Hi3518-ARMv5TE
serial_num=Yi22CN-test
port=8080
scope=onvif://www.onvif.org/Profile/Streaming
scope=onvif://www.onvif.org/hardware/Hi3518
scope=onvif://www.onvif.org/name/Yi-Ants-22CN
user=admin
password=CHANGE_ME
adv_enable_media2=0
adv_fault_if_unknown=0
adv_fault_if_set=0
adv_synology_nvr=0
name=HQ
width=1280
height=720
url=rtsp://%s:28554/ch0_0.h264
type=H264
bitrate=0
framerate=25
audio_encoder=NONE
audio_decoder=NONE
ptz=0
events=0
''')
write('etc/lighttpd.conf', '''server.document-root = "/tmp/hd1/yi-onvif/www/"
server.port = 8080
server.bind = "0.0.0.0"
server.upload-dirs = ( "/tmp" )
server.modules = ( "mod_cgi" )
server.pid-file = "/tmp/yi-onvif-http.pid"
server.errorlog = "/tmp/yi-onvif-http-error.log"
server.event-handler = "select"
server.network-backend = "write"
server.max-fds = 64
server.max-connections = 4
server.max-request-size = 64
server.max-read-idle = 10
server.max-write-idle = 10
server.max-keep-alive-requests = 0
server.stat-cache-engine = "disable"
cgi.assign = ( "_service" => "" )
''')
for d in ['device_service_files','media_service_files','media2_service_files','ptz_service_files',
          'events_service_files','deviceio_service_files','generic_files']:
    shutil.copytree(src/d, pkg/'www/onvif'/d, dirs_exist_ok=True)
shutil.copytree(src/'wsd_files',pkg/'etc/wsd',dirs_exist_ok=True)
for service in ['device','media','media2','ptz','events','deviceio']:
    write('www/onvif/'+service+'_service', '''#!/bin/sh
cd /tmp/hd1/yi-onvif/www/onvif || exit 1
exec /tmp/hd1/yi-onvif/bin/onvif_simple_server -c /tmp/yi-onvif.conf '''+service+'''_service
''',True)

write('setup.sh', '''#!/bin/sh
set -eu
BASE=/tmp/hd1/yi-onvif
[ -f "$BASE/etc/onvif.conf" ] || { echo "Extract yi-onvif into the root of the SD card."; exit 1; }
printf 'New ONVIF password for admin (8+ characters, letters/digits/@_.!-): '
trap 'stty echo 2>/dev/null || true' EXIT HUP INT TERM
stty -echo
IFS= read -r PASS
stty echo
printf '\\n'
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
''', True)
write('start.sh', '''#!/bin/sh
set -eu
BASE=/tmp/hd1/yi-onvif
[ -f "$BASE/etc/onvif.conf" ] || { echo 'Wrong SD location'; exit 1; }
awk -F= '$1=="password" && $2!="" && $2!="CHANGE_ME" {ok=1} END {exit !ok}' "$BASE/etc/onvif.conf" || { echo "Run sh $BASE/setup.sh first"; exit 1; }
for f in /tmp/yi-onvif-http.pid /tmp/yi-onvif-wsd.pid /tmp/yi-onvif-filter.pid; do
    if [ -f "$f" ] && kill -0 "$(cat "$f")" 2>/dev/null; then
        echo "A PID from $f is running; run stop.sh or inspect it first."; exit 1
    fi
done
IFACE=$(awk '$2=="00000000" {print $1;exit}' /proc/net/route)
[ -n "$IFACE" ] || IFACE=ra0
cat "$BASE/etc/onvif.conf" > /tmp/yi-onvif.conf
printf '\\nifs=%s\\n' "$IFACE" >> /tmp/yi-onvif.conf
chmod 600 /tmp/yi-onvif.conf
"$BASE/bin/lighttpd" -tt -f "$BASE/etc/lighttpd.conf"
"$BASE/bin/rtsp_filter" > /tmp/yi-onvif-filter.log 2>&1 &
FILTER_PID=$!
echo "$FILTER_PID" > /tmp/yi-onvif-filter.pid
sleep 1
kill -0 "$FILTER_PID" 2>/dev/null || { echo 'RTSP filter failed. Run diag.sh'; exit 1; }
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
echo 'First test is video only. No autostart or flash changes.'
''',True)
write('stop.sh', '''#!/bin/sh
for f in /tmp/yi-onvif-wsd.pid /tmp/yi-onvif-http.pid /tmp/yi-onvif-filter.pid; do
    [ -f "$f" ] || continue
    PID=$(cat "$f")
    case "$PID" in ''|*[!0-9]*) echo "Invalid PID in $f"; continue;; esac
    if [ -r "/proc/$PID/cmdline" ]; then
        CMD=$(tr '\\000' ' ' < "/proc/$PID/cmdline")
        case "$CMD" in /tmp/hd1/yi-onvif/bin/*) kill "$PID" 2>/dev/null;; *) echo "PID $PID belongs to another program; skipped";; esac
    fi
done
echo 'Stop requested. Existing RTSP and fritz-smh are untouched.'
''',True)
write('diag.sh', '''#!/bin/sh
date -u
uname -a
cat /proc/meminfo
for f in /tmp/yi-onvif-filter.log /tmp/yi-onvif-http-console.log /tmp/yi-onvif-http-error.log /tmp/yi-onvif-wsd-console.log /tmp/yi-onvif-wsd_simple_server.log /tmp/yi-onvif-onvif_simple_server.log; do
    if [ -f "$f" ]; then echo "$f"; tail -n 25 "$f"; fi
done
''',True)

write('README.txt', '''YI 22CN ONVIF — experimental test 3, for UniFi Protect 7.3.70

Built for ARM926EJ-S / ARMv5TE, little-endian Linux, software floating point.
Static musl binaries: do not depend on the camera's uClibc libraries.
Runtime on this 22CN Linux 3.0.8 camera: verified. Authenticated ONVIF
requests, unicast WS-Discovery and RTSP 1280x720: verified.
Adoption in UniFi Protect 7.3.70 still requires a test in Protect.

1. Back up the SD card. Extract the yi-onvif folder into its root.
   Keep all existing fritz-smh files. Do not copy compiler/source files to SD.
2. In Telnet, check that the binaries run:
   /tmp/hd1/yi-onvif/bin/onvif_simple_server -h
   /tmp/hd1/yi-onvif/bin/wsd_simple_server -h
   /tmp/hd1/yi-onvif/bin/lighttpd -v
   STOP if you see Illegal instruction, Segmentation fault, or cannot execute.
3. Set a separate ONVIF password:
   sh /tmp/hd1/yi-onvif/setup.sh
4. Start manually:
   sh /tmp/hd1/yi-onvif/start.sh
5. In Protect enable Discover Third-Party Cameras, adopt with admin and your
   ONVIF password. First try on the same network/VLAN as the Protect console.
   Manual address if needed: CAMERA_IP, ONVIF port 8080.
6. If it fails, run:
   sh /tmp/hd1/yi-onvif/diag.sh
   Review logs before sharing. Do not share etc/onvif.conf or /tmp/yi-onvif.conf.

Stop: sh /tmp/hd1/yi-onvif/stop.sh
Restarting the camera stops this package; there is no autostart.
No installation script writes to firmware partitions or changes fritz-smh.

Only one HQ H.264 profile is advertised initially. Resolution 1280x720 and
25 fps is approximate (ffprobe estimated 25.08); resolution was verified: correct etc/onvif.conf after
checking the actual RTSP stream. URL is rtsp://CAMERA_IP:28554/ch0_0.h264.
The original unfiltered endpoint on port 554 remains available.
The small TCP relay filters client-to-camera interleaved RTCP and corrects
Content-Base/RTP-Info ports. It does not transcode or modify video payloads.
Use RTSP over TCP for the filtered endpoint; UDP is not proxied.
If changed after adoption, remove and re-adopt the camera in Protect.
No snapshot, audio advertisement, motion events, PTZ or AI integration yet.
ONVIF authentication does NOT add a password to the existing RTSP server.
Camera UTC time must be correct for WS-UsernameToken authentication.
SD is FAT32: Unix permissions do not protect the saved password on the card.

Provenance: see BUILD-INFO.json and LICENSE files. Companion source archive
contains modified ONVIF sources, dependencies and build scripts. Full Zig
compiler distribution is not included in the camera package/source archive.
''')
shutil.copy2(root/'rtsp_filter',pkg/'bin/rtsp_filter')
shutil.copy2(src/'LICENSE',pkg/'LICENSE-onvif-GPLv3.txt')
shutil.copy2(root/'lighttpd-1.4.79/COPYING',pkg/'LICENSE-lighttpd.txt')
shutil.copy2(root/'mbedtls-2.28.10/LICENSE',pkg/'LICENSE-mbedtls.txt')
shutil.copy2(root/'json-c-json-c-0.18-20240915/COPYING',pkg/'LICENSE-json-c.txt')
shutil.copy2(root/'zig-aarch64-macos-0.14.1/lib/libc/musl/COPYRIGHT',pkg/'LICENSE-musl.txt')
info={'onvif_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip(),
      'target':'arm-linux.3.0.8-musleabi / arm926ej_s', 'zig':'0.14.1', 'lighttpd':'1.4.79',
      'mbedtls':'2.28.10', 'json-c':'0.18', 'runtime_tested':True,
      'sha256':{str(p.relative_to(pkg)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((pkg/'bin').iterdir())}}
write('BUILD-INFO.json',json.dumps(info,indent=2)+'\n')
archive=root/'yi22cn-onvif-test3.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(pkg.rglob('*')):
        if p.is_file(): z.write(p,p.relative_to(pkg.parent))
print(archive, archive.stat().st_size)
