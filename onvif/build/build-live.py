from pathlib import Path
import os,subprocess
R=Path(__file__).resolve().parent
os.environ['ZIG_GLOBAL_CACHE_DIR']=str(R/'zig-cache')
os.environ['ZIG_LOCAL_CACHE_DIR']=str(R/'zig-local-cache')
S=R/os.environ.get('YI_LIVE_SOURCE','live555-a0eb8f918e83914c10c6c6a358eb2bb4d778f577')
# Older corresponding-source bundles already contain the socket/track patches,
# but need this additional TCP fix. Never silently omit an interleaved RTP packet.
p=S/'liveMedia/RTPInterface.cpp'
rtp=p.read_text().replace('framingHeader, 4, False','framingHeader, 4, True')
if 'shutdown(socketNum, SHUT_RDWR)' not in rtp:
 rtp=rtp.replace('removeStreamSocket(socketNum, 0xFF);',
                 'shutdown(socketNum, SHUT_RDWR);\n\tremoveStreamSocket(socketNum, 0xFF);')
p.write_text(rtp)
s=(S/'config.linux-no-openssl').read_text().replace(' -O2 ',' -Os -ffunction-sections -fdata-sections -DNO_STD_LIB=1 -DALLOW_RTSP_SERVER_PORT_REUSE=1 ')
s=s.replace('C_COMPILER =\t\tcc','C_COMPILER =\t\t'+str(R/'arm-cc')).replace('CPLUSPLUS_COMPILER =\tc++','CPLUSPLUS_COMPILER =\t'+str(R/'arm-cxx')).replace('LINK =\t\t\tc++ -o','LINK =\t\t\t'+str(R/'arm-cxx')+' -static -Wl,--gc-sections -o').replace('ar cr ',str(R/'arm-ar')+' cr ')
(S/'config.yi22cn').write_text(s)
subprocess.run(['./genMakefiles','yi22cn'],cwd=S,check=True)
for d in ['UsageEnvironment','groupsock','BasicUsageEnvironment','liveMedia']:
 subprocess.run(['make','-j4'],cwd=S/d,check=True)
