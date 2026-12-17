"""Assemble a self-contained end-user edition and a separate source archive.

Usage: python scripts/deliver.py <output directory> [illustrated book]
Only whitelisted files are copied. Never sweep local caches or the workspace
into a distribution. Existing, unrelated files at the destination stay put.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
R = ROOT/'artifacts/renders'
STUDIO = [
    ('assembled','机身正面'),('exploded','整机爆炸图'),('rear','机身背面'),
    ('articulated','屏幕与闪光灯'),('selfie','屏幕朝前'),('tilt','屏幕朝上'),
    ('ports','侧面接口'),('battery','电池与卡槽'),('optical','卡口与光路'),
    ('curtains','快门机构'),('exposure','曝光狭缝'),('electronics','主板与芯片'),
]
ORTHO = [('front','正面'),('rear','背面'),('top','顶部'),('bottom','底部'),
         ('left','握柄侧'),('right','接口侧'),('three-quarter','斜前方')]
MANIFEST = ROOT/'public/assembly-manifest.json'
DATA = json.loads(MANIFEST.read_text(encoding='utf-8'))
MODULES = {m['moduleId']:m['nameZh'] for m in DATA['modules']}
PARTS = {p['partId']:p for p in DATA['parts']}

def check(ok, reason):
    if not ok: raise ValueError(reason)

def digest(path):
    value=hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda:stream.read(1024*1024), b''):value.update(data)
    return value.hexdigest()

def png(file, size):
    with file.open('rb') as stream:
        header=stream.read(24)
    check(header[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',header[16:])==size, file)
    return file

def csv_table():
    out=io.StringIO(newline='')
    writer=csv.writer(out)
    writer.writerow(['部件编号','中文名','英文名','总成','所属部件','步骤','步骤内容','前置部件',
                     '方向（从机背看）','沿轴行程 mm','Blender X','Blender Y','Blender Z',
                     '开始帧','移出帧','展示帧','分件页','总成图页','分件图片','说明'])
    page=7
    for index, (module,name) in enumerate(MODULES.items(),1):
        keys=sorted(k for k,p in PARTS.items() if p['moduleId']==module)
        half=(len(keys)+1)//2
        for j,key in enumerate(keys):
            p=PARTS[key]
            x,y,z=p['explodeAxis']
            direction=('左' if x>0 else '右' if x<0 else '')+('前' if z>0 else '后' if z<0 else '')+('上' if y>0 else '下' if y<0 else '')
            step=p['step']
            title=DATA['steps'][step-1]['titleZh']
            start=1+30*(step-1)
            check(key in DATA['steps'][step-1]['partIds'],key)
            check(all(before in PARTS for before in p['dependsOn']),key)
            writer.writerow([key,p['nameZh'],p['nameEn'],name,p['parentId'],step,title,' | '.join(p['dependsOn']),
                             direction,round(p['explodeDistance']*1000,4),x,-z,y,start,start+12,start+30,
                             page+int(len(keys)>12 and j>=half),16+index,'分件图/'+key[6:]+'.png',p['descriptionZh']])
        page+=1+int(len(keys)>12)
    check(page==17,'Part pagination has changed')
    data=out.getvalue()
    rows=list(csv.reader(io.StringIO(data)))
    check(len(rows)==101 and {row[0] for row in rows[1:]}==set(PARTS),'Table IDs')
    check(all(len(row)==20 for row in rows),'Malformed CSV')
    return data.encode('utf-8-sig')

def user_files(pdf):
    check(len(PARTS)==100 and len(MODULES)==8 and len(DATA['steps'])==40,'Manifest')
    check(MANIFEST.read_bytes()==(ROOT/'dist/assembly-manifest.json').read_bytes(),'Rebuild viewer')
    subprocess.run([sys.executable,str(ROOT/'scripts/tests/check-illustrated-index.py'),str(pdf)],check=True)
    files={
        'Nikon-Z50II.blend':ROOT/'artifacts/z50ii_master.blend',
        'Z50II-Offline.html':ROOT/'release/Z50II-Offline.html',
        'Z50II-结构图册.pdf':pdf,
        '使用说明.md':ROOT/'docs/使用说明.md',
        '验收记录.md':ROOT/'artifacts/validation/acceptance.md',
        '零件清单.csv':csv_table(),
        '第三方许可.txt':ROOT/'public/third-party-notices.txt',
    }
    for n,(key,name) in enumerate(STUDIO,1):
        hires=n<=2
        path=R/(key+'-studio'+('-hires' if hires else '')+'.png')
        files[f'预览/{n:02d}-{name}.png']=png(path,(3200,2400) if hires else (1600,1200))
    for n,(key,name) in enumerate(ORTHO,1):
        files[f'预览/正投影/{n:02d}-{name}.png']=png(R/'silhouette'/f'{key}.png',(1080,1080))
    for module,name in MODULES.items():
        code=module[:2]
        files[f'预览/总成爆炸图/{code}-{name}.png']=png(R/'modules'/f'{code}.png',(1600,1200))
    for code in [k[6:] for k in PARTS]+['01-008-detail','08-017-detail']:
        files[f'分件图/{code}.png']=png(R/'parts'/f'{code}.png',(720,504))
    check(sum(s.endswith('.png') for s in files)==129,'Plate count')
    return files

def project_files():
    # Source distribution remains usable without the PDF or a new Blender build.
    names=['.editorconfig','.gitignore','package.json','pnpm-lock.yaml','tsconfig.json','index.html',
           'playwright.config.ts','vite.config.ts','vitest.config.ts','README.md','docs/使用说明.md',
           'references/z50ii/reference-map.md','artifacts/validation/acceptance.md',
           'artifacts/validation/performance.json','artifacts/z50ii_master.blend']
    for root,ext in {
        'src':{'.ts','.css'}, 'tests':{'.json','.ts','.png'}, 'scripts':{'.ps1','.mjs','.py'},
        'blender':{'.py'},'public':{'.json','.glb','.png','.webp','.hdr','.txt','.js','.wasm'},
        'artifacts/textures':{'.png','.json'},
    }.items():
        for path in sorted((ROOT/root).rglob('*')):
            if path.is_file() and path.suffix in ext and '__pycache__' not in path.parts:
                check(path.resolve().is_relative_to(ROOT),path)
                names.append(path.relative_to(ROOT).as_posix())
    for key,_ in STUDIO:names.append('artifacts/renders/'+key+'-studio.png')
    for key,_ in ORTHO:names.append('artifacts/renders/silhouette/'+key+'.png')
    check(len(names)==len(set(names)) and len([n for n in names if n.endswith('.glb')])==16,'Project files')
    return {name:ROOT/name for name in names}

def install(file, target):
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() and digest(file)==digest(target): return
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        staged=Path(temp)/'new'
        shutil.copyfile(file,staged)
        check(digest(file)==digest(staged),file)
        staged.replace(target)

def archive(destination, name, files):
    filename=destination/(name+'.zip')
    hashes={}
    for entry,path in sorted(files.items()):
        check(path.is_file() and path.stat().st_size>0,path)
        hashes[entry]=digest(path)
    manifest=''.join(f'{value}  {entry}\n' for entry,value in hashes.items())
    with tempfile.TemporaryDirectory(dir=destination) as temp:
        pending=Path(temp)/'pending.zip'
        with zipfile.ZipFile(pending,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for entry in hashes:
                compression=(zipfile.ZIP_STORED if Path(entry).suffix in {'.png','.webp','.pdf','.blend'}
                             else zipfile.ZIP_DEFLATED)
                z.write(files[entry],name+'/'+entry,compress_type=compression)
            z.writestr(name+'/SHA256SUMS.txt',manifest.encode('utf-8'))
        with zipfile.ZipFile(pending,'r') as z:
            check(len(z.infolist())==len(hashes)+1,'Archive member count')
            for entry,expected in hashes.items():
                with z.open(name+'/'+entry) as item:
                    state=hashlib.sha256()
                    for block in iter(lambda:item.read(1048576), b''): state.update(block)
                    check(state.hexdigest()==expected,entry)
            check(z.read(name+'/SHA256SUMS.txt').decode()==manifest,'Archive manifest')
        pending.replace(filename)
        if name=='Z50II-精修版':
            txt=Path(temp)/'checksums'
            txt.write_bytes(manifest.encode('utf-8'))
            install(txt,destination/'SHA256SUMS.txt')
    print(filename.name,len(hashes)+1,'items,',filename.stat().st_size,'bytes, SHA256',digest(filename))

def main():
    if len(sys.argv) not in (2,3):
        raise SystemExit('Usage: python scripts/deliver.py OUTPUT_DIR [PDF_FILE]')
    dest=Path(sys.argv[1]).resolve()
    check(dest!=ROOT and dest not in ROOT.parents and dest!=dest.parent,'Choose a dedicated folder')
    if dest.is_relative_to(ROOT):
        check(dest.relative_to(ROOT).parts[0] not in {'scripts','src','blender','tests','public','artifacts'},dest)
    dest.mkdir(exist_ok=True,parents=True)
    pdf=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else ROOT/'output/pdf/Z50II-结构图册.pdf'
    files=user_files(pdf)
    with tempfile.TemporaryDirectory(dir=dest) as temp:
        for entry,file in files.items():
            target=dest/entry
            check(target.resolve().is_relative_to(dest),target)
            if isinstance(file,bytes):
                f=Path(temp)/entry
                f.write_bytes(file)
                file=f
            install(file,target)
    archive(dest,'Z50II-精修版',{name:dest/name for name in files})
    archive(dest,'Z50II-工程源码',project_files())

if __name__=='__main__':main()
