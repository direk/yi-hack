from pathlib import Path
import shutil,hashlib,json,zipfile,subprocess
R=Path(__file__).resolve().parent
P=R/'package-native/yi-onvif'
shutil.copytree(R/'package/yi-onvif',P,dirs_exist_ok=True)
def write(name,text,ex=False):
 p=P/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text)
 if ex:p.chmod(0o755)
for name in ['yi_normalize','yi_h264_server']:shutil.copy2(R/name,P/'bin'/name)
(P/'bin/rtsp_filter').unlink(missing_ok=True)
p=P/'etc/onvif.conf';p.write_text(p.read_text().replace('test3','test4'))
p=P/'start.sh';s=p.read_text();s=s.replace('/tmp/yi-onvif-filter.pid; do','/tmp/yi-native-normalize.pid /tmp/yi-native-rtsp.pid; do')
a=s.index('"$BASE/bin/rtsp_filter"');b=s.index('"$BASE/bin/lighttpd" -D',a)
s=s[:a]+'''FIFO=/tmp/yi-normalized.h264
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
'''+s[b:]
s=s.replace("echo 'First test is video only. No autostart or flash changes.'","echo 'Video only, normalized H264 stream copy. All processing runs on camera.'")
write('start.sh',s,True)
p=P/'stop.sh';s=p.read_text().replace('/tmp/yi-onvif-filter.pid; do','/tmp/yi-onvif-filter.pid /tmp/yi-native-normalize.pid /tmp/yi-native-rtsp.pid; do');write('stop.sh',s,True)
p=P/'diag.sh';s=p.read_text().replace('for f in /tmp/yi-onvif-filter.log','for f in /tmp/yi-native-normalize.log /tmp/yi-native-rtsp.log /tmp/yi-onvif-filter.log');write('diag.sh',s,True)
write('boot.sh','''#!/bin/sh
# Called at the end of fritz-smh SD startup. No firmware partition writes.
BASE=/tmp/hd1/yi-onvif
sleep 2
sh "$BASE/start.sh" > /tmp/yi-onvif-boot.log 2>&1
''',True)
write('README.txt','''Yi Ants 22CN / Hi3518 / ARMv5TE - ONVIF for UniFi Protect 7.3.70
Test 4: camera-only H264 header normalization, no video re-encoding.

User confirmed adoption and picture in Protect. Two simultaneous clients and
reconnection decoded successfully. No computer, go2rtc, or external proxy needed.
Stream: rtsp://CAMERA_IP:28554/ch0_0.h264
ONVIF: http://CAMERA_IP:8080/onvif/device_service
Original fritz-smh RTSP stays at port554. Video only; audio/events/snapshot absent.

Install yi-onvif at the SD root. Keep your existing etc/onvif.conf when upgrading.
For a new installation, run sh /tmp/hd1/yi-onvif/setup.sh to set the ONVIF password.
Start: sh /tmp/hd1/yi-onvif/start.sh
Stop: sh /tmp/hd1/yi-onvif/stop.sh
Restart: stop.sh, then start.sh.
Diagnostics: sh /tmp/hd1/yi-onvif/diag.sh (review before sharing).
The stream may need about15 seconds to collect H264 parameters after startup.

Optional SD startup hook, appended once to test/equip_test.sh after fritz-smh:
# BEGIN yi-onvif native startup
[ ! -f /tmp/hd1/yi-onvif/boot.sh ] || sh /tmp/hd1/yi-onvif/boot.sh &
# END yi-onvif native startup
The hook is installed on the tested camera, with the prior script backed up.
No firmware partitions changed. Removing the hook disables automatic startup.
Camera reboot with this hook has not yet been tested.

Native components: FFmpeg7.1.1 libraries (single-threaded RTSP/H264 bitstream
filters only), live5552024-10-24 RTSP server (shared H264 FIFO source).
Live555 patches: accept SO_REUSEPORT unsupported by Linux3.0.8; trackID=0;
IPv4 required, SO_REUSEADDR enabled for immediate restart;
server session timeout disabled. ARMv5 Linux kuser atomics support C++ runtime.

ONVIF password is separate from RTSP access; original RTSP is unauthenticated.
Keep device time correct for ONVIF WSSE. SD/FAT32 cannot enforce file permissions.
Source/relink archive: yi22cn-onvif-test4-sources.tar.gz. Build scripts and source
include all changes; obtain Zig0.14.1 for your build host separately.
''')
for source,target in [(R/'FFmpeg-n7.1.1/COPYING.LGPLv2.1','LICENSE-FFmpeg-LGPL2.1.txt'),(R/'live555-a0eb8f918e83914c10c6c6a358eb2bb4d778f577/COPYING','LICENSE-live555-GPL3.txt'),(R/'live555-a0eb8f918e83914c10c6c6a358eb2bb4d778f577/COPYING.LESSER','LICENSE-live555-LGPL3.txt')]:shutil.copy2(source,P/target)
for lib in ['libcxx','libcxxabi','libunwind']:shutil.copy2(R/'zig-aarch64-macos-0.14.1/lib'/lib/'LICENSE.TXT',P/('LICENSE-'+lib+'.txt'))
info=json.loads((P/'BUILD-INFO.json').read_text());info.update(ffmpeg='7.1.1',live555_commit='a0eb8f918e83914c10c6c6a358eb2bb4d778f577',protect_picture_user_confirmed=True,computer_bridge_required=False,video_reencoded=False)
info['sha256']={str(p.relative_to(P)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((P/'bin').iterdir())}
write('BUILD-INFO.json',json.dumps(info,indent=2)+'\n')
for p in list(P.glob('*.sh'))+list((P/'www/onvif').glob('*_service')):subprocess.run(['/bin/sh','-n',str(p)],check=True)
with zipfile.ZipFile(R/'yi22cn-onvif-test4.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(P.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(P.parent))
print('Native package assembled; shell syntax verified.')
