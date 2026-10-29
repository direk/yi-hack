from pathlib import Path
import os,subprocess
R=Path(__file__).resolve().parent
os.environ['ZIG_GLOBAL_CACHE_DIR']=str(R/'zig-cache');os.environ['ZIG_LOCAL_CACHE_DIR']=str(R/'zig-local-cache')
S=R/os.environ.get('YI_LIVE_SOURCE','live555-a0eb8f918e83914c10c6c6a358eb2bb4d778f577')
a=[str(R/'arm-cxx'),'-Os','-std=c++20','-DNO_STD_LIB=1','-DNO_OPENSSL=1','-static','-Wl,--gc-sections','yi_h264_server.cpp','arm_sync.o','-o','yi_h264_server']
a+=['-I'+str(S/d/'include') for d in ['liveMedia','groupsock','UsageEnvironment','BasicUsageEnvironment']]
a += [str(S/d/('lib'+d+'.a')) for d in ['liveMedia','groupsock','BasicUsageEnvironment','UsageEnvironment']]
subprocess.run([str(R/'arm-cc'),'-Os','-c','arm_sync.c','-o','arm_sync.o'],check=True)
subprocess.run(a,check=True)
subprocess.run(['/opt/homebrew/opt/llvm/bin/llvm-strip','yi_h264_server'],check=True)
