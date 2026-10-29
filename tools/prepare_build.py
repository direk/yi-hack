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
  if {Path(m.name).parts[0] for m in tar.getmembers()}!={'yi22cn-onvif-test4-sources'}:p.error('Unexpected source archive layout.')
  tar.extractall(tmp,filter='data')
 build=Path(tmp)/'yi22cn-onvif-test4-sources'
 for source in (ROOT/'onvif/src').glob('*'):
  if source.suffix in ('.c','.cpp'):shutil.copy2(source,build/source.name)
 for source in (ROOT/'onvif/build').glob('*.py'):shutil.copy2(source,build/source.name)
 shutil.copy2(ROOT/'onvif/build/legacy/rtsp_filter.c',build/'rtsp_filter.c')
 build.rename(target)
print('Prepared build tree:',target)
