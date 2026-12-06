from pathlib import Path
import os, subprocess, shutil

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ['ZIG_GLOBAL_CACHE_DIR'] = str(ROOT / 'zig-cache')
os.environ['ZIG_LOCAL_CACHE_DIR'] = str(ROOT / 'zig-local-cache')
ZIG = Path(os.environ.get('YI_ZIG',str(ROOT/'zig-aarch64-macos-0.14.1/zig'))).expanduser().resolve()
CC = ROOT / 'arm-cc'
CC.write_text('#!/bin/sh\nexec "' + str(ZIG) + '" cc -target arm-linux.3.0.8-musleabi -mcpu=arm926ej_s "$@"\n')
CC.chmod(0o755)
AR = ROOT / 'arm-ar'
AR.write_text('#!/bin/sh\nexec "' + str(ZIG) + '" ar "$@"\n')
AR.chmod(0o755)

def run(*args, cwd=ROOT):
    print('RUN', *map(str,args), flush=True)
    subprocess.run(list(map(str,args)), cwd=cwd, check=True)

toolchain = ROOT / 'arm-toolchain.cmake'
toolchain.write_text(f'''set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR arm)
set(CMAKE_C_COMPILER "{CC}")
set(CMAKE_AR "{AR}")
set(CMAKE_C_FLAGS_INIT "-Os -ffunction-sections -fdata-sections")
set(CMAKE_EXE_LINKER_FLAGS_INIT "-static -Wl,--gc-sections")
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
''')
prefix = ROOT / 'deps'
run('cmake', '-S', 'json-c-json-c-0.18-20240915', '-B', 'build-json',
    '-DCMAKE_TOOLCHAIN_FILE='+str(toolchain), '-DBUILD_SHARED_LIBS=OFF',
    '-DCMAKE_POLICY_VERSION_MINIMUM=3.5', '-DBUILD_TESTING=OFF', '-DDISABLE_WERROR=ON', '-DCMAKE_INSTALL_PREFIX='+str(prefix))
run('cmake', '--build', 'build-json', '-j', '4')
run('cmake', '--install', 'build-json')

# Build only the upstream authentication primitives used by ONVIF.
mbed = ROOT / 'mbedtls-2.28.10'
objects = []
for name in ['sha1', 'base64', 'platform_util', 'constant_time']:
    out = ROOT / ('mbed-'+name+'.o')
    run(CC, '-Os', '-ffunction-sections', '-fdata-sections', '-I'+str(mbed/'include'),
        '-c', mbed/'library'/f'{name}.c', '-o', out)
    objects.append(out)
run(AR, 'rcs', ROOT/'libauth.a', *objects)

src = ROOT / 'source'
# All new state and configuration lives in RAM or on SD, never in flash.
for name in ['onvif_simple_server.c', 'onvif_notify_server.c', 'wsd_simple_server.c']:
    p = src/name
    s = p.read_text().replace('/etc/onvif_simple_server.conf', '/tmp/hd1/yi-onvif/etc/onvif.conf')
    s = s.replace('/var/log/', '/tmp/yi-onvif-').replace('/var/run/', '/tmp/yi-onvif-')
    p.write_text(s)
p=src/'utils.c'
s=p.read_text()
if '#ifdef USE_ZLIB\n#include <zlib.h>\n#endif' not in s:
    s=s.replace('#include <zlib.h>', '#ifdef USE_ZLIB\n#include <zlib.h>\n#endif')
p.write_text(s)
binary_dir = ROOT/'package/yi-onvif/bin'
binary_dir.mkdir(parents=True, exist_ok=True)
common = ['device_service', 'media_service', 'media2_service', 'ptz_service',
          'events_service', 'deviceio_service', 'fault', 'conf', 'utils', 'log', 'ezxml_wrapper']
for program, names in [('onvif_simple_server', common), ('wsd_simple_server', ['utils', 'log', 'ezxml_wrapper'])]:
    run(CC, '-Os', '-static', '-s', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
        '-DHAVE_MBEDTLS', '-D_GNU_SOURCE', '-I'+str(prefix/'include'), '-I'+str(mbed/'include'),
        *[src/(n+'.c') for n in [program]+names], src/'ezxml/ezxml.c',
        ROOT/'libauth.a', prefix/'lib/libjson-c.a', '-lpthread', '-lrt', '-lm',
        '-o', binary_dir/program)

# CMake static builds expect an explicit table of built-in modules.
(ROOT/'lighttpd-1.4.79/src/plugin-static.h').write_text(
    '\n'.join('PLUGIN_INIT('+m+')' for m in ['mod_cgi','mod_indexfile','mod_staticfile'])+'\n')
p=ROOT/'lighttpd-1.4.79/src/CMakeLists.txt'
s=p.read_text().replace('SET_TARGET_PROPERTIES(lighttpd PROPERTIES ENABLE_EXPORTS ON)',
    'SET_TARGET_PROPERTIES(lighttpd PROPERTIES ENABLE_EXPORTS OFF)')
s=s.replace('add_target_properties(lighttpd LINK_FLAGS "-Wl,-export-dynamic")',
    'add_target_properties(lighttpd LINK_FLAGS "")')
p.write_text(s)
# Linux before 4.3 has no ambient capabilities: EINVAL means this operation
# is unsupported. Keep failures fatal for other errors (e.g. EPERM).
p=ROOT/'lighttpd-1.4.79/src/server.c'
s=p.read_text().replace(
    'if (prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0L, 0L, 0L) < 0) {',
    'if (prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0L, 0L, 0L) < 0 && errno != EINVAL) {')
p.write_text(s)
run('cmake', '-S', 'lighttpd-1.4.79', '-B', 'build-lighttpd',
    '-DCMAKE_TOOLCHAIN_FILE='+str(toolchain), '-DCMAKE_POLICY_VERSION_MINIMUM=3.5', '-DBUILD_STATIC=ON',
    '-DWITH_PCRE2=OFF', '-DWITH_PCRE=OFF', '-DWITH_ZLIB=OFF', '-DBUILD_TESTING=OFF',
    '-DCMAKE_EXE_LINKER_FLAGS=-static -s -Wl,--gc-sections')
run('cmake', '--build', 'build-lighttpd', '--target', 'lighttpd', '-j', '4')
run(CC, '-Os', '-static', '-s', ROOT/'rtsp_filter.c', '-lpthread', '-o', binary_dir/'rtsp_filter')
run(CC, '-print-target-triple')
shutil.copy2(ROOT/'build-lighttpd/build/lighttpd', binary_dir/'lighttpd')
run('file', *binary_dir.iterdir())
