#!/usr/bin/env python3
"""Verify the tested runtime and create English release assets without network access."""
from pathlib import Path
import argparse, hashlib, io, json, re, shutil, subprocess, tarfile, tempfile, zipfile
ROOT=Path(__file__).resolve().parents[1]
PKG=ROOT/'sd/yi-onvif'
PREFIX='yi22cn-onvif-test5-sources'
def sha(b):return hashlib.sha256(b).hexdigest()
def verify():
 expected=json.loads((ROOT/'onvif/runtime-manifest.json').read_text())['files'];actual={}
 for p in PKG.rglob('*'):
  if p.is_file():
   rel=p.relative_to(PKG)
   if rel.parts[0] in ('bin','etc','www') or p.suffix=='.sh':actual[rel.as_posix()]=sha(p.read_bytes())
 assert actual==expected,'Runtime changed; establish a newly tested release reference.'
 assert re.findall(r'^password=(.*)$',(PKG/'etc/onvif.conf').read_text(),re.M)==['CHANGE_ME']
 for p in list(PKG.glob('*.sh'))+list((PKG/'www/onvif').glob('*_service'))+[ROOT/'sd/test/equip_test.sh']:
  subprocess.run(['/bin/sh','-n',str(p)],check=True,capture_output=True)
 blocks=links=0
 pages=[ROOT/'README.md',PKG/'README.md',ROOT/'tools/README.md',*sorted((ROOT/'docs').glob('*.md')),*sorted((ROOT/'onvif').rglob('*.md'))]
 for p in pages:
  text=p.read_text()
  for block in re.findall(r'```sh\n(.*?)```',text,re.S):
   subprocess.run(['/bin/sh','-n'],input=block,text=True,check=True,capture_output=True);blocks+=1
  for target in re.findall(r'\]\(([^)]+)\)',text):
   if '://' not in target and not target.startswith('#'):
    assert (p.parent/target.split('#')[0]).exists(),f'Broken link: {p} -> {target}';links+=1
  assert not re.search(r'[\u0105\u0107\u0119\u0142\u0144\u00f3\u015b\u017a\u017c\u0104\u0106\u0118\u0141\u0143\u00d3\u015a\u0179\u017b]',text),f'Non-English documentation: {p}'
 edit=next(b for b in re.findall(r'```sh\n(.*?)```',(ROOT/'docs/INSTALLATION.md').read_text(),re.S) if 'BOOT=' in b)
 with tempfile.TemporaryDirectory(prefix='yi-hook-test-') as directory:
  sd=Path(directory)/'sd';(sd/'test').mkdir(parents=True);boot=sd/'test/equip_test.sh'
  original='#!/bin/sh\necho original-startup\n';boot.write_text(original)
  for _ in range(2):subprocess.run(['/bin/sh'],input=edit.replace('/tmp/hd1',str(sd)),text=True,check=True,capture_output=True)
  assert boot.read_text().count('# BEGIN yi-onvif native startup')==1
  assert boot.read_text().startswith(original)
  assert (sd/'test/equip_test.sh.before-yi-onvif-test5').read_text()==original
 assert (ROOT/'sd/test/equip_test.sh').read_text().count('# BEGIN yi-onvif native startup')==1
 return {'release':'onvif-test5','runtime_files_verified':len(actual),'documented_shell_blocks_checked':blocks,'relative_links_checked':links,'autostart_edit':'idempotent on simulated SD','camera_contacted':False,'cold_boot_tested':False,'documentation_language':'English','runtime_sha256':actual}
def tar_bytes(tar,name,data):
 info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644;tar.addfile(info,io.BytesIO(data))
def package(source):
 shutil.rmtree(PKG/'docs',ignore_errors=True);shutil.copytree(ROOT/'docs',PKG/'docs')
 for name in ('README.md','README.txt'):shutil.copy2(ROOT/'onvif'/('PACKAGE-'+name+'.in'),PKG/name)
 result=verify();out=ROOT/'dist';out.mkdir(exist_ok=True)
 runtime=out/'yi22cn-onvif-test5.zip'
 with zipfile.ZipFile(runtime,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(PKG.rglob('*')):
   if p.is_file():z.write(p,'yi-onvif/'+p.relative_to(PKG).as_posix())
 docs=out/'yi22cn-onvif-test5-documentation.zip'
 with zipfile.ZipFile(docs,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted((ROOT/'docs').rglob('*')):
   if p.is_file():z.write(p,'docs/'+p.relative_to(ROOT/'docs').as_posix())
  z.writestr('README.md','# Yi22CN documentation\n\nStart with [manual installation](docs/INSTALLATION.md).\n')
 sources=out/'yi22cn-onvif-test5-sources.tar.gz'
 overlays={p.name:p for p in (ROOT/'onvif/src').glob('*') if p.suffix in ('.c','.cpp','.h')}
 overlays.update({p.name:p for p in (ROOT/'onvif/build').glob('*.py')})
 overlays['rtsp_filter.c']=ROOT/'onvif/build/legacy/rtsp_filter.c'
 for name in ('check_rtsp_decode.py','probe_rtsp_backpressure.py'):
  overlays['tools/'+name]=ROOT/'tools'/name
 with tarfile.open(source,'r:gz') as old,tarfile.open(sources,'w:gz') as new:
  seen=set()
  for m in old:
   parts=Path(m.name).parts
   assert parts and parts[0] in ('yi22cn-onvif-test4-sources','yi22cn-onvif-test5-sources') and '..' not in parts and not Path(m.name).is_absolute()
   assert not any(x in parts for x in ('private','workbench','.git'))
   rel='/'.join(parts[1:])
   if rel.startswith(('docs/','package-native/yi-onvif/','runtime/')) or rel in ('README.md','BUILD-NATIVE.txt'):continue
   if parts[1:2]==('live555-a0eb8f918e83914c10c6c6a358eb2bb4d778f577',) and parts[-1] in ('Makefile','config.yi22cn'):continue
   m.name=PREFIX+('/'+rel if rel else '')
   # PAX 'path' overrides TarInfo.name for long filenames. Rebuild it using
   # the new prefix instead of leaving a second test4 archive root behind.
   m.pax_headers.pop('path',None)
   if m.linkname.startswith(parts[0]+'/'):
    m.linkname=PREFIX+m.linkname[len(parts[0]):]
    m.pax_headers.pop('linkpath',None)
   if m.isfile():
    seen.add(rel)
    data=overlays[rel].read_bytes() if rel in overlays else old.extractfile(m).read()
    if rel=='live555-a0eb8f918e83914c10c6c6a358eb2bb4d778f577/liveMedia/RTPInterface.cpp':
     data=data.replace(b'framingHeader, 4, False',b'framingHeader, 4, True')
     if b'shutdown(socketNum, SHUT_RDWR)' not in data:
      data=data.replace(b'removeStreamSocket(socketNum, 0xFF);',b'shutdown(socketNum, SHUT_RDWR);\n\tremoveStreamSocket(socketNum, 0xFF);')
    assert not re.search(rb'/Users/[^/\s]+/\.codex/',data),f'Generated host path: {rel}'
    m.size=len(data);new.addfile(m,io.BytesIO(data))
   else:new.addfile(m)
  for name,path in overlays.items():
   if name not in seen:tar_bytes(new,PREFIX+'/'+name,path.read_bytes())
  for path in PKG.glob('*.sh'):tar_bytes(new,PREFIX+'/runtime/'+path.name,path.read_bytes())
  tar_bytes(new,PREFIX+'/runtime/onvif.conf',(PKG/'etc/onvif.conf').read_bytes())
  for name in ('README.md','README.txt'):tar_bytes(new,PREFIX+'/runtime/'+name,(ROOT/'onvif'/('PACKAGE-'+name+'.in')).read_bytes())
  new.add(ROOT/'docs',arcname=PREFIX+'/docs')
  new.add(ROOT/'onvif/LICENSE.custom-MIT',arcname=PREFIX+'/LICENSE.custom-MIT')
  tar_bytes(new,PREFIX+'/README.md',b'# Yi22CN corresponding sources\n\nRead docs/BUILDING.md. Complete modified dependencies and build scripts.\nObtain Zig0.14.1 separately. Device credentials and build outputs are excluded.\n')
  tar_bytes(new,PREFIX+'/BUILD-NATIVE.txt',(ROOT/'docs/BUILDING.md').read_bytes())
  for p in sorted(PKG.rglob('*')):
   if p.is_file() and p.relative_to(PKG).parts[0]!='bin':new.add(p,arcname=PREFIX+'/package-native/yi-onvif/'+p.relative_to(PKG).as_posix())
 with tarfile.open(sources,'r:gz') as check:
  assert {Path(m.name).parts[0] for m in check.getmembers()}=={PREFIX}
  assert check.getmember(PREFIX+'/yi_au.h').isfile()
  assert check.getmember(PREFIX+'/runtime/start.sh').isfile()
 artifacts=[runtime,sources,docs]
 for p in (runtime,docs):
  with zipfile.ZipFile(p) as z:assert z.testzip() is None
 (out/'SHA256SUMS').write_text(''.join(sha(p.read_bytes())+'  '+p.name+'\n' for p in artifacts))
 result['artifacts']={p.name:{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in artifacts}
 (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--check',action='store_true')
 parser.add_argument('--source-bundle',type=Path)
 args=parser.parse_args()
 if args.check:report=verify()
 else:
  source=(args.source_bundle or ROOT/'.build-inputs/test4-sources.tar.gz').resolve()
  if not source.is_file():parser.error('Supply --source-bundle with the complete corresponding-source tarball.')
  if source==(ROOT/'dist/yi22cn-onvif-test5-sources.tar.gz').resolve():parser.error('Source input must be outside dist.')
  report=package(source)
 print(json.dumps({k:v for k,v in report.items() if k not in ('runtime_sha256','artifacts')},indent=2))
