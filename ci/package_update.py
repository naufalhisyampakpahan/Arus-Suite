"""Build verified source-only compact updater from current application source."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import importlib.util,json,re,sys,tempfile,shutil,hashlib
root=Path(__file__).resolve().parents[1];scripts=root/'ci/windows/update'
spec=importlib.util.spec_from_file_location('source_update',scripts/'apply_update.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
_,marker=m.marker((root/'web/app.js').read_text(encoding='utf8'));version=re.search(r'\d+\.\d+',marker)[0];label='Arus-Update-'+version
out=Path(sys.argv[1] if len(sys.argv)>1 else root/'dist'/(label+'.zip')).resolve();out.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as t:
 stage=Path(t)/label;payload=stage/'payload';payload.mkdir(parents=True)
 for folder in ('arus','web'):
  for f in (root/folder).rglob('*'):
   if not f.is_file() or '__pycache__' in f.parts or f.suffix in ('.pyc','.pyo'):continue
   if f.is_symlink() or not f.resolve().is_relative_to(root):raise ValueError('External or symlink source')
   p=payload/f.relative_to(root);p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,p)
 manifest={f.relative_to(payload).as_posix():m.digest(f) for f in sorted(payload.rglob('*')) if f.is_file()}
 m.verify_payload(payload,manifest)
 for f in ('apply_update.py','Apply-Update.cmd','BACA-DULU.txt'):shutil.copyfile(scripts/f,stage/f)
 for f in ('LICENSE','COPYRIGHT.md'):shutil.copyfile(root/f,stage/f)
 (stage/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True),encoding='utf8')
 with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=8) as z:
  for f in sorted(stage.rglob('*')):
   if f.is_file():z.write(f,label+'/'+f.relative_to(stage).as_posix())
with ZipFile(out) as z:
 assert z.testzip() is None
 with tempfile.TemporaryDirectory() as t:
  z.extractall(t);st=Path(t)/label;m.verify_payload(st/'payload',json.loads((st/'manifest.json').read_text()))
print(marker,len(manifest),'payload files',out.stat().st_size,'bytes',hashlib.sha256(out.read_bytes()).hexdigest())
