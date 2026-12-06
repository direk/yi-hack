#!/usr/bin/env python3
"""Prepare a fresh build tree from complete corresponding sources and tracked code."""
from pathlib import Path
import argparse,shutil,tarfile,tempfile
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('source_bundle',type=Path)
p.add_argument('--output',type=Path,default=ROOT/'.build/yi-onvif')
a=p.parse_args();target=a.output.resolve()
if target.exists():p.error('Output already exists; choose a fresh directory.')
target.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(dir=target.parent,prefix='yi-sources-') as tmp:
 with tarfile.open(a.source_bundle) as tar:
  roots={Path(m.name).parts[0] for m in tar.getmembers()}
  if len(roots)!=1 or not roots.issubset({'yi22cn-onvif-test4-sources','yi22cn-onvif-test5-sources'}):p.error('Unexpected source archive layout.')
  archive_root=next(iter(roots))
  tar.extractall(tmp,filter='data')
 build=Path(tmp)/archive_root
 for source in (ROOT/'onvif/src').glob('*'):
  if source.suffix in ('.c','.cpp','.h'):shutil.copy2(source,build/source.name)
 for source in (ROOT/'onvif/build').glob('*.py'):shutil.copy2(source,build/source.name)
 shutil.copy2(ROOT/'onvif/build/legacy/rtsp_filter.c',build/'rtsp_filter.c')
 runtime=build/'runtime';runtime.mkdir(exist_ok=True)
 for source in (ROOT/'sd/yi-onvif').glob('*.sh'):shutil.copy2(source,runtime/source.name)
 shutil.copy2(ROOT/'sd/yi-onvif/etc/onvif.conf',runtime/'onvif.conf')
 for name in ('README.md','README.txt'):shutil.copy2(ROOT/'onvif'/('PACKAGE-'+name+'.in'),runtime/name)
 build.rename(target)
print('Prepared build tree:',target)
