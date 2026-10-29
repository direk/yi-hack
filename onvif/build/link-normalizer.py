from pathlib import Path
import os,subprocess
R=Path(__file__).resolve().parent
os.environ['ZIG_GLOBAL_CACHE_DIR']=str(R/'zig-cache');os.environ['ZIG_LOCAL_CACHE_DIR']=str(R/'zig-local-cache')
a=[str(R/'arm-cc'),'-Os','-I'+str(R/'build-ffmpeg'),'-I'+str(R/'FFmpeg-n7.1.1'),'yi_normalize.c',str(R/'build-ffmpeg/libavcodec/aom_film_grain.o'),'-static','-Wl,--gc-sections','-o','yi_normalize']
a+=[str(R/'build-ffmpeg'/d/(d+'.a')) for d in ['libavformat','libavcodec','libavutil']]
a+=['-lm']
subprocess.run(a,check=True)
subprocess.run(['/opt/homebrew/opt/llvm/bin/llvm-strip','yi_normalize'],check=True)
