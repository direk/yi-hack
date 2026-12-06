from pathlib import Path
import os,subprocess
ROOT=Path(__file__).resolve().parent
os.environ['ZIG_GLOBAL_CACHE_DIR']=str(ROOT/'zig-cache')
os.environ['ZIG_LOCAL_CACHE_DIR']=str(ROOT/'zig-local-cache')
def run(*args,cwd=ROOT):
    print('RUN',*map(str,args),flush=True)
    subprocess.run(list(map(str,args)),cwd=cwd,check=True)
zig=Path(os.environ.get('YI_ZIG',str(ROOT/'zig-aarch64-macos-0.14.1/zig'))).expanduser().resolve()
for name,cmd in [('arm-cc','cc -target arm-linux.3.0.8-musleabi -mcpu=arm926ej_s'),('arm-ar','ar'),('arm-cxx','c++ -target arm-linux.3.0.8-musleabi -mcpu=arm926ej_s'),('arm-ranlib','ar s')]:
    p=ROOT/name;p.write_text(f'#!/bin/sh\nexec "{zig}" {cmd} "$@"\n');p.chmod(0o755)
ff=ROOT/'FFmpeg-n7.1.1'
build=ROOT/'build-ffmpeg';build.mkdir(exist_ok=True)
run(ff/'configure','--enable-cross-compile','--target-os=linux','--arch=arm','--cpu=arm926ej_s',
    '--cc='+str(ROOT/'arm-cc'),'--cxx='+str(ROOT/'arm-cxx'),'--ar='+str(ROOT/'arm-ar'),
    '--ranlib='+str(ROOT/'arm-ranlib'),'--nm=/opt/homebrew/opt/llvm/bin/llvm-nm',
    '--strip=/opt/homebrew/opt/llvm/bin/llvm-strip','--disable-asm','--disable-autodetect','--disable-pthreads','--disable-w32threads','--disable-os2threads',
    '--disable-shared','--enable-static','--disable-debug','--disable-doc',
    '--disable-ffplay','--disable-ffprobe','--disable-avdevice','--disable-swscale',
    '--disable-swresample','--disable-postproc','--disable-everything','--disable-programs',
    '--enable-protocol=file,pipe,tcp,udp,rtp','--enable-demuxer=rtsp','--enable-muxer=h264',
    '--enable-parser=h264','--enable-bsf=h264_metadata,dump_extradata,extract_extradata,h264_mp4toannexb',
    '--enable-network','--extra-cflags=-Os -ffunction-sections -fdata-sections',
    '--extra-ldflags=-static -Wl,--gc-sections',cwd=build)
run('make','-j','4','libavformat/libavformat.a','libavcodec/libavcodec.a','libavutil/libavutil.a','libavcodec/aom_film_grain.o',cwd=build)


run("python3",ROOT/"link-normalizer.py")
