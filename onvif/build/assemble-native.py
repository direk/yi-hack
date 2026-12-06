from pathlib import Path
import shutil, hashlib, json, zipfile, subprocess, os

R=Path(__file__).resolve().parent
P=R/'package-native/yi-onvif'
T=R/'runtime'
if not (T/'start.sh').is_file():
    raise SystemExit('Missing maintained runtime templates; prepare this tree with tools/prepare_build.py.')
shutil.copytree(R/'package/yi-onvif',P,dirs_exist_ok=True)
for name in ['yi_normalize','yi_h264_server']:
    shutil.copy2(R/name,P/'bin'/name)
(P/'bin/rtsp_filter').unlink(missing_ok=True)
for p in T.glob('*.sh'):
    shutil.copy2(p,P/p.name)
    (P/p.name).chmod(0o755)
for name in ['README.md','README.txt']:
    shutil.copy2(T/name,P/name)
shutil.copy2(T/'onvif.conf',P/'etc/onvif.conf')
if (R/'docs').is_dir():
    shutil.copytree(R/'docs',P/'docs',dirs_exist_ok=True)
for source,target in [
    (R/'FFmpeg-n7.1.1/COPYING.LGPLv2.1','LICENSE-FFmpeg-LGPL2.1.txt'),
    (R/'live555-a0eb8f918e83914c10c6c6a358eb2bb4d778f577/COPYING','LICENSE-live555-GPL3.txt'),
    (R/'live555-a0eb8f918e83914c10c6c6a358eb2bb4d778f577/COPYING.LESSER','LICENSE-live555-LGPL3.txt')]:
    shutil.copy2(source,P/target)
zig=Path(os.environ.get('YI_ZIG',str(R/'zig-aarch64-macos-0.14.1/zig'))).expanduser().resolve()
for library in ['libcxx','libcxxabi','libunwind']:
    shutil.copy2(zig.parent/'lib'/library/'LICENSE.TXT',P/('LICENSE-'+library+'.txt'))
shutil.copy2(R/'LICENSE.custom-MIT',P/'LICENSE-custom-MIT.txt')
info=json.loads((P/'BUILD-INFO.json').read_text())
info.update(release='test5',ffmpeg='7.1.1',
    live555_commit='a0eb8f918e83914c10c6c6a358eb2bb4d778f577',
    video_transport='timestamped access units over local Unix datagrams',
    runtime_tested=False,protect_picture_user_confirmed=False,
    computer_bridge_required=False,video_reencoded=False)
info['sha256']={str(p.relative_to(P)):hashlib.sha256(p.read_bytes()).hexdigest()
    for p in sorted((P/'bin').iterdir())}
(P/'BUILD-INFO.json').write_text(json.dumps(info,indent=2)+'\n')
for p in list(P.glob('*.sh'))+list((P/'www/onvif').glob('*_service')):
    subprocess.run(['/bin/sh','-n',str(p)],check=True)
with zipfile.ZipFile(R/'yi22cn-onvif-test5.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(P.rglob('*')):
        if p.is_file():z.write(p,p.relative_to(P.parent))
print('Test5 package assembled. Newly built binaries require camera validation.')
