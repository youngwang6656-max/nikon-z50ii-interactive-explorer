"""Cross-check PDF callouts, links and frame numbers against the viewer manifest."""
from pathlib import Path
import json
import re
import sys
from pypdf import PdfReader

base = Path(__file__).resolve().parents[2]
pdf = PdfReader(sys.argv[1] if len(sys.argv)>1 else base/'output/pdf/Z50II-结构图册.pdf')
data = json.loads((base/'public/assembly-manifest.json').read_text('utf-8'))
parts = {p['partId'][6:]:p for p in data['parts']}
assert len(pdf.pages)==len(pdf.outline)==25
assert all(pdf.get_destination_page_number(item)==i for i,item in enumerate(pdf.outline))
pages = {p.indirect_reference.idnum:i for i,p in enumerate(pdf.pages,1)}
text = {i:p.extract_text() for i,p in enumerate(pdf.pages,1)}
links = {}
urls = []
for i,p in enumerate(pdf.pages,1):
    links[i]=[]
    assert '/25' in text[i].replace(' ','')
    for a in p['/Annots']:
        annot=a.get_object()
        if '/Dest' in annot:
            links[i].append(pages[annot['/Dest'][0].idnum])
        else:
            uri=annot['/A']['/URI']
            assert uri.startswith('https://') and i==25
            urls.append(uri)
assert len(urls)==len(set(urls))==6
assert set(links[2][-8:])==set(range(17,25))
assert links[1]==[2,3,4,5,6,7,17,25]
catalog={}
for n in range(7,17):
    entries=re.findall(r'^(\d\d-\d{3})\n[^\n]+\n第 (\d+) 步\nF (\d+)\n向([前后左右上下]+)  (\d+) mm',text[n],re.M)
    for key,step,frame,direction,travel in entries:
        assert key not in catalog
        p=parts[key]
        x,y,z=p['explodeAxis']
        axis=('左' if x>0 else '右' if x<0 else '')+('前' if z>0 else '后' if z<0 else '')+('上' if y>0 else '下' if y<0 else '')
        assert int(step)==p['step'] and int(frame)==30*(p['step']-1)+13
        assert axis==direction and int(travel)==round(p['explodeDistance']*1000)
        assert links[n][3]==int(key[:2])+16
        catalog[key]=n
assert len(catalog)==len(parts)==100
located=set()
for n in range(17,25):
    keys=re.findall(r'^(\d\d-\d{3})$',text[n],re.M)
    assert [catalog[k] for k in keys]==links[n][3:-1]
    for key in keys:
        assert int(key[:2])==n-16 and key not in located
        located.add(key)
assert located==set(catalog)
for i,s in enumerate(data['steps']):
    assert links[6][i+3]==catalog[s['partIds'][0][6:]]
    expected=[f'{i+1:02d}',s['titleZh'],str(len(s['partIds'])),str(1+i*30),str(13+i*30)]
    assert '\n'.join(expected) in text[6]
    for pid in s['partIds']: assert parts[pid[6:]]['step']==i+1
print('Passed:',len(pages),'pages,',sum(map(len,links.values())),'internal links,',len(urls),
      'URLs,',len(catalog),'catalog records,',len(located),'plate labels, 40 step targets.')
