"""Generate the illustrated A4 field index from the production renders.

Run render_catalog.py, catalog_anchors.py and render_modules.py first. Needs
reportlab and current Microsoft YaHei, Arial and Consolas on Windows.
"""
from pathlib import Path
import json
import os
import sys
from reportlab import rl_config
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfgen import canvas

rl_config.useA85 = False
BASE = Path(__file__).resolve().parents[1]
R = BASE/'artifacts'/'renders'
OUT = Path(sys.argv[1]) if len(sys.argv)>1 else BASE/'output/pdf/Z50II-结构图册.pdf'
OUT.parent.mkdir(parents=True,exist_ok=True)
manifest = json.loads((BASE/'public/assembly-manifest.json').read_text(encoding='utf-8'))
parts = {p['partId'][6:]:p for p in manifest['parts']}
modules = manifest['modules']
groups = [[k for k in sorted(parts) if k.startswith(m['moduleId'][:2])] for m in modules]
anchors = json.loads((R/'anchors.json').read_text())
assert len(parts)==100 and set(parts)==set(anchors)
assert len(manifest['steps'])==40 and len(modules)==8
assert all((R/'parts'/f'{k}.png').is_file() for k in parts)
fonts = {'CN':'msyh.ttc','B':'msyhbd.ttc','M':'consola.ttf','MB':'consolab.ttf','A':'arial.ttf','AB':'arialbd.ttf'}
for name, file in fonts.items():
    pm.registerFont(TTFont(name,str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/file)))

ink,gray,light,tint,teal,red,white = '#14242E','#4A5D67','#CAD3D6','#F0F3F4','#006B72','#BB3528','#FFFFFF'
W,H = landscape(A4)
M = 31
contents = []
for i, ids in enumerate(groups):
    split=(len(ids)+1)//2
    for j,chunk in enumerate([ids[:split],ids[split:]] if len(ids)>12 else [ids]):
        contents.append((i,j,chunk))
start = {chunk[0][:2]:i for i,(_,j,chunk) in enumerate(contents,7) if j==0}
leaf = {k:i for i,(_,j,chunk) in enumerate(contents,7) for k in chunk}
end = len(contents)+15
assert end == 25
C=canvas.Canvas(str(OUT),pagesize=(W,H),pageCompression=1,invariant=True,lang='zh-CN')
C.setTitle('Nikon Z50II 机身结构图册 | 100 个部件与 40 步拆解')
C.setAuthor('Z50II Interactive Explorer')
C.setSubject('机身、爆炸图、活动机构、零件索引和 Blender 时间轴')
C.setCreator('Z50II Interactive Explorer / Blender 4.5')
C.showOutline()
used=set()

def color(s):
    return HexColor(s)

def tx(x,y,s,size=11,font='CN',fill=ink,align='left',maxw=None):
    s=str(s)
    if maxw:
        size=min(size,maxw/pm.stringWidth(s,font,1))
    assert size>=7.3,(s,size)
    f=pm.getFont(font)
    absent=[v for v in s if ord(v) not in f.face.charWidths]
    assert not absent, (s, absent, font)
    width=pm.stringWidth(s,font,size)
    if align=='center': x-=width/2
    elif align=='right': x-=width
    assert x>8 and x+width<W-8 and y>6 and y<H-3, (s,x,y,width)
    C.setFillColor(color(fill)); C.setFont(font,size)
    C.drawString(x,y,s)

def line(x1,y1,x2,y2,stroke=light,w=.6):
    C.setStrokeColor(color(stroke));C.setLineWidth(w);C.line(x1,y1,x2,y2)

def rect(x,y,w,h,fill):
    C.setFillColor(color(fill));C.rect(x,y,w,h,stroke=0,fill=1)

def picture(path,x,y,w,h):
    assert path.is_file(),path
    C.drawImage(str(path),x,y,width=w,height=h,preserveAspectRatio=True,anchor='c',mask='auto')

def hero(key,x,y,w):
    version='-hires' if key in ('assembled','exploded') and (R/f'{key}-studio-hires.png').exists() else ''
    picture(R/f'{key}-studio{version}.png',x,y,w,w*.75)

def link(page,x1,y1,x2,y2):
    C.linkRect('',f'leaf{page}',(x1,y1,x2,y2),relative=0,thickness=0)

def page(n,title,section):
    C.bookmarkPage('leaf'+str(n))
    C.addOutlineEntry(f'{n:02d}   {title}', 'leaf'+str(n), level=0)
    if n!=1:
        tx(M,H-31,'Z50II',13,'AB')
        tx(M+53,H-30,section,9,'MB',teal)
        tx(W-M,H-30,'返回总图   /   02' if n!=2 else '返回目录   /   01',9,'CN',teal,'right')
        link(2 if n!=2 else 1,W-M-84,H-39,W-M,H-17)
        line(M,H-42,W-M,H-42)
        tx(M,H-73,title,21,'B')
    line(M,37,W-M,37)
    tx(M,19,'NIKON  Z50II',9,'AB',ink)
    tx(M+83,19,'机身教学模型    /    内部结构为推定，勿作实机维修依据',8.4,'CN',gray)
    if n!=1:
        tx(W-M-170,19,'目录  01',8.4,'CN',teal)
        tx(W-M-105,19,'步骤  06',8.4,'CN',teal)
        link(1,W-M-173,11,W-M-128,33)
        link(6,W-M-108,11,W-M-65,33)
    tx(W-M,18,f'{n:02d} / {end}',10,'MB',ink,'right')

def direction(p):
    x,y,z=p['explodeAxis']
    return ('左' if x>0 else '右' if x<0 else '')+('前' if z>0 else '后' if z<0 else '')+('上' if y>0 else '下' if y<0 else '')

def cover():
    page(1,'机身结构图册','')
    tx(M,553,'INTERACTIVE   /   STRUCTURE  LAB',10,'MB',teal)
    tx(W-M,553,'BODY   /   DX       2026.12',10,'M',gray,'right')
    line(M,540,W-M,540)
    x=294
    width=W-M-x
    hero('assembled',x,104,width)
    tx(M,466,'Nikon',26,'AB')
    tx(M-2,402,'Z50II',67,'AB')
    rect(M,377,28,3,red)
    tx(M,329,'机身结构图册',26,'B')
    tx(M,301,'8 个模块   /   100 个部件   /   40 步拆解',11,'CN',gray)
    tx(M,261,'从卡口往里看，快门、盖玻璃和传感器',10.4,'CN',ink)
    tx(M,244,'依次排列。按图中编号搜索，即可在',10.4,'CN',ink)
    tx(M,227,'交互模型里查看或拆出对应部件。',10.4,'CN',ink)
    for j,(i,label) in enumerate([(2,'爆炸总图'),(3,'六面正投影'),(4,'活动机构'),(5,'光路与主板'),(6,'拆解时间轴'),(7,'分件索引'),(17,'总成爆炸图'),(25,'资料与精度')]):
        a=M+(j%2)*122
        b=170-(j//2)*31
        line(a,b+16,a+108,b+16)
        tx(a,b,f'{i:02d}',10,'MB',teal)
        tx(a+23,b,label,10,'CN')
        link(i,a,b-7,a+108,b+16)
    tx(x,80,'01   /   装配状态',10,'B')
    tx(x+105,80,'第 1 帧   ·   前侧视角   ·   镜头接口保留',9.4,'CN',gray)
    tx(W-M,80,'100 PARTS',9.4,'MB',teal,'right')
    C.showPage()

def overview():
    page(2,'爆炸总图','01   /   EXPLODED  VIEW')
    tx(W-M,525,'第 1201 帧     /     点击两侧名称可跳到对应的总成爆炸图',10,'CN',gray,'right')
    w=598
    x=(W-w)/2
    h=.75*w
    y=52
    hero('exploded',x,y,w)
    # Each ID is a visible surface, not a bounding-box center.
    left=[('06-007','闪光灯外壳',.90),('02-002','握柄橡胶',.65),('03-001','Z 卡口环',.40),('05-001','电池',.18)]
    right=[('07-004','屏幕盖玻璃',.87),('04-001','主电路板',.62),('01-001','主机架',.42),('08-005','接口子板',.21)]
    for side,rows in ((-1,left),(1,right)):
        for k,name,t in rows:
            u,v,area,r=anchors[k]
            assert area>600 and r>4
            px,py=x+w*u,y+h*v
            baseline=y+h*t
            lx=x-6 if side<0 else x+w+6
            knee=px+side*min(abs(lx-px)*.62, abs(baseline-py)*1.12)
            for stroke,lw in ((white,2.05),(teal,.78)):
                line(px,py,knee,baseline,stroke,lw)
                line(knee,baseline,lx,baseline,stroke,lw)
            C.setFillColor(color(teal));C.setStrokeColor(color(white));C.setLineWidth(1.05)
            C.circle(px,py,2.9,stroke=1,fill=1)
            a=M if side<0 else W-M
            align='left' if side<0 else 'right'
            tx(a,baseline+7,k,11,'MB',teal,align)
            tx(a,baseline-12,name,10.6,'B',ink,align)
            target=16+int(k[:2])
            tx(a,baseline-28,f'p. {target:02d}',8.5,'M',gray,align)
            link(target,min(lx,a),baseline-36,max(lx,a),baseline+24)
    C.showPage()

def elevations():
    page(3,'机身六面正投影','02   /   ORTHOGRAPHIC  VIEWS')
    tx(W-M,525,'六面使用同一比例。前方指向卡口，后方指向显示屏。',10,'CN',gray,'right')
    for i,(id,title) in enumerate([('front','正面'),('rear','背面'),('top','顶部'),('left','握柄侧'),('right','接口侧'),('bottom','底部')]):
        x=M+(i%3)*264
        y=285-(i//3)*229
        line(x,y+222,x+251,y+222)
        tx(x,y+203,'0'+str(i+1),9.5,'MB',teal)
        tx(x+19,y+203,title,10,'B')
        picture(R/'silhouette'/(id+'.png'),x+22,y-4,211,211)
        if i==5:
            step=211/157
            line(x+206,y+5,x+206+step*25,y+5,ink,.9)
            for j in [0,1]: line(x+206+j*step*25,y+2,x+206+j*step*25,y+8,ink,.9)
            tx(x+222,y+11,'25 mm',8,'M',ink,'center')
    C.showPage()

def study(n,title,items):
    page(n,title,'03   /   MECHANISMS' if n==4 else '04   /   INTERNAL  STRUCTURE')
    tx(W-M,525,'点击配图进入对应分件页',9.5,'CN',teal,'right')
    for j,(key,number,heading,caption,note,dest) in enumerate(items):
        x=M+j%2*397
        y=287-j//2*227
        w=236
        hero(key,x,y+27,w)
        link(dest,x,y+27,x+w,y+27+.75*w)
        x+=w+14
        tx(x,y+190,number,10,'MB',teal)
        tx(x,y+158,heading,13.2,'B',ink,maxw=128)
        for l,text in enumerate(caption):
            tx(x,y+128-l*16,text,9.7,'CN',gray,maxw=131)
        line(x,y+48,x+126,y+48)
        tx(x,y+29,note,9.1,'CN',teal,maxw=131)
        link(dest,x,y+19,x+130,y+44)
    C.showPage()

def studies():
    study(4,'活动机构的四个观察位置',[
      ('articulated','F 1981','侧开与弹起',[
        '从整机状态打开屏幕，再弹',
        '起闪光灯。比较两套机构的',
        '转轴方向，观察灯罩下方的',
        '横轴和屏幕边缘的铰臂。'],'06-007   /   灯头外壳',13),
      ('tilt','F 2681','屏幕向上',[
        '先将屏幕向侧面完全展开，',
        '再用横轴调俯仰。第 2641 帧',
        '朝前，第 2741 帧朝下，',
        '第 2821 帧朝后。'],'07-007   /   铰链转轴',14),
      ('ports','F 2110','两组侧面接口',[
        '从机身接口侧看，上盖内为',
        '麦克风和耳机插孔。下盖内',
        '是较小的 D 型 HDMI 和',
        'USB Type-C 插座。'],'08-005   /   接口子板',15),
      ('battery','F 2250','共用舱门',[
        '打开底部舱门，查看电池和',
        '存储卡的相对位置。切换到',
        '“电池与存储”，可单独',
        '观察卡槽导轨与双排触点。'],'05-005   /   SD 卡槽',12),
    ])
    study(5,'从入光到读出',[
      ('optical','03   /   29-38','光路分层',[
        '前方为 Z 卡口，圆形内腔向',
        '矩形开口过渡。向后依次可',
        '见帘幕、盖玻璃、传感器和',
        '载板。间隔按展示需要放大。'],'03-001   /   Z 卡口环',10),
      ('curtains','03   /   32-34','快门开启',[
        '前后两组帘幕在开口两侧',
        '收拢。画面外沿可见导向',
        '连杆和驱动罩。帘片数量与',
        '传动方式按教学需要简化。'],'03-008   /   快门框架',10),
      ('exposure','F 2467','曝光狭缝',[
        '进入“快门与传感器”，点',
        '“看狭缝”。两帘先后经过',
        '感光面，露出中间一条区域。',
        '播放速度已放慢。'],'03-009   /   DX 感光面',10),
      ('electronics','04   /   20-24','读出与散热',[
        '主板正面的处理器周围有',
        '焊盘和引出线。对照第 22 步',
        '的导热垫，找出它在第 23 步',
        '露出的封装表面。'],'04-002   /   影像处理器',11),
    ])

def timeline():
    page(6,'40 步拆解时间轴','05   /   FRAME  INDEX')
    tx(W-M,525,'每步 30 帧。起点后 12 帧沿轴移出，后 18 帧移至展示位。',9.8,'CN',gray,'right')
    for c in range(2):
        x=M+400*c
        for dx,s in zip((0,38,193,235,301),('步骤','本步内容','件数','起始帧','移出完成帧')):
            tx(x+dx,491,s,9,'B',teal)
        line(x,484,x+379,484,teal,.9)
        for i,s in enumerate(manifest['steps'][20*c:20*(c+1)]):
            n=s['step']
            y=469-i*19.8
            if not i%2:
                rect(x-2,y-5,383,19.7,tint)
            tx(x+3,y,f'{n:02d}',10,'MB',teal)
            tx(x+38,y,s['titleZh'],9.6,'CN',ink,maxw=150)
            tx(x+212,y,len(s['partIds']),10,'M',gray,'right')
            f=1+30*(n-1)
            tx(x+264,y,f,10,'M',gray,'right')
            tx(x+345,y,f+12,10,'MB',ink,'right')
            link(leaf[s['partIds'][0][6:]],x,y-5,x+379,y+13)
    line(M,79,W-M,79)
    tx(M,57,'点击任一行跳到本步首件。第 1201 帧查看完整爆炸图，第 1277 帧开始逆序复装，第 1901 帧回到整机。',10.1,'CN',gray)
    C.showPage()

notes={
    1:'承力件中，带圆形开口的是卡口支撑结构。对照 01-005 的四个角柱，找出传感器载板的安装位置。',
    2:'以机背为准辨认左右。握柄在摄影者右手一侧，麦克风、耳机、HDMI 与 USB 接口位于另一侧。',
    3:'卡口与快门沿同一光轴排列。盖玻璃和传感器是两个可独立选择的模型部件，真实封装工艺未核实。',
    4:'电路板、封装与导热结构分层显示。芯片位置、走线与焊点为工程示意，拆分仅用于解释功能。',
    5:'电池与 SD 卡向机身底部退出。卡槽内的两排触点与存储卡背面相对应，卡片用作结构示例。',
    6:'取景器内部包含显示屏和遮光通道。闪光灯灯罩与反光杯绕同一横轴翻起，热靴留在顶壳上。',
    7:'观察 07-002 至 07-004 的三个显示层，再沿屏幕侧边找到两根铰臂与转轴。面板按熄屏状态展示。',
    8:'排线按连接关系示意成形。机壳螺钉做出十字槽和螺旋牙，自由拆解只演示轴向位移。'
}

def catalog(n,i,j,ids):
    more=len(groups[i])>12
    m=modules[i]
    title=m['nameZh']+(('   /   细部与操作件' if i==1 else '   /   排线与紧固件') if j else '')
    if more and not j:
        title=m['nameZh']+('   /   壳体与舱门' if i==1 else '   /   插座与信号')
    page(n,title,f'06   /   MODULE  {i+1:02d}     {m["nameEn"].upper()}')
    tx(W-M,524,f'{ids[0]}  -  {ids[-1]}',11,'MB',teal,'right')
    intro=notes[i+1]
    if j:
        intro=('拨盘的滚花、挡位文字和同轴电源环均为几何细节。观察快门释放按钮与电源环在顶盖上的相对位置。'
               if i==1 else '同组垫圈随螺钉布置，下图只放大其中一枚。比较排线弯折段与插接端的差别。')
    tx(M,494,intro,9.65,'CN',gray,maxw=630)
    tx(W-M,494,f'总成爆炸图    /    {17+i}',9.6,'CN',teal,'right')
    link(17+i,W-M-106,483,W-M,509)
    cols=4 if len(ids)!=9 else 3
    rows=(len(ids)+cols-1)//cols
    cw=(W-M*2+14)/cols
    ch=416/rows
    for counter,id in enumerate(ids):
        p=parts[id]
        assert id not in used
        used.add(id)
        x=M+counter%cols*cw
        y=480-(counter//cols+1)*ch
        w=cw-14
        line(x,y+ch-1,x+w,y+ch-1)
        base=id+'-detail' if id in ('01-008','08-017') else id
        picture(R/'parts'/(base+'.png'),x+7,y+45,w-14,ch-55)
        tx(x,y+28,id,10,'MB',teal)
        name={'01-008':'肩带环加强件（单侧）','08-017':'垫圈组（六枚示一）'}.get(id,p['nameZh'])
        tx(x+46,y+28,name,10.6,'B',ink,maxw=w-46)
        step=p['step']
        f=30*(step-1)+13
        tx(x,y+11,f'第 {step:02d} 步',8.7,'CN',gray)
        tx(x+49,y+11,'F '+str(f).zfill(4),9,'M',gray)
        tx(x+w,y+11,f'向{direction(p)}  {round(1000*p["explodeDistance"])} mm',9,'CN',ink,'right')
        link(6,x,y+4,x+w,y+42)
    tx(M,47,'图示大小各自适配。F 为沿轴移出完成帧，毫米数值为模型教学行程。输入编号即可在交互版检索。',8.6,'CN',gray)
    C.showPage()


def positions(points):
    """Fit rows close to their projected anchors with a minimum row height."""
    keys=sorted(points,key=lambda k:points[k][0])
    mid=max(len(keys)-10,min(10,sum(points[k][0]<W/2 for k in keys)))
    mid=max(min(3,len(keys)//2),min(len(keys)-min(3,len(keys)//2),mid))
    slots=[]
    for side,subset in ((-1,keys[:mid]),(1,keys[mid:])):
        x=129 if side==-1 else W-129
        count=len(subset)
        step=min(62.,395/max(count-1,1))
        # Bounded isotonic regression after subtracting the required spacing.
        stack=[]
        for j,y in enumerate(sorted(points[k][1] for k in subset)):
            stack.append((y-j*step,1))
            while len(stack)>1 and stack[-2][0]/stack[-2][1]>stack[-1][0]/stack[-1][1]:
                a,b=stack.pop()
                c,d=stack.pop()
                stack.append((a+c,b+d))
        for total,num in stack:
            v=max(86,min(481-step*(count-1),total/num))
            for _ in range(num):
                j=len(slots) if side<0 else len(slots)-mid
                slots.append((x,v+j*step))
    return slots

def routes(points,slots):
    """Assign labels by minimum cost and check actual leader intersections."""
    import math
    def cross(p,q,r):
        return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    def intersects(p,q,r,s):
        return cross(p,q,r)*cross(p,q,s)<0 and cross(r,s,p)*cross(r,s,q)<0
    def costs(k,q):
        p=points[k]
        length=math.dist(p,q)
        penalty=0
        for key,r in points.items():
            if key==k:continue
            u=sum((r[i]-p[i])*(q[i]-p[i]) for i in (0,1))/length**2
            if 0<u<1:
                penalty+=max(0,6-abs(cross(p,q,r))/length)*18
        return length+penalty
    # Exact assignment. The largest group has just twenty points.
    keys=list(points)
    n=len(keys)
    weights=[[costs(key,q) for q in slots] for key in keys]
    a,b,match,prev=([0]*(n+1) for _ in range(4))
    for i in range(1,n+1):
        match[0]=i
        j=0
        cost=[float('inf')]*(n+1)
        done=set()
        while match[j]:
            done.add(j)
            h=match[j]
            for k in range(1,n+1):
                if k not in done:
                    v=weights[h-1][k-1]-a[h]-b[k]
                    if v<cost[k]: cost[k],prev[k]=v,j
            delta,nxt=min((cost[k],k) for k in range(1,n+1) if k not in done)
            for k in range(n+1):
                if k in done:
                    a[match[k]]+=delta
                    b[k]-=delta
                else:cost[k]-=delta
            j=nxt
        while j:
            match[j]=match[prev[j]]
            j=prev[j]
    order=[keys[j-1] for j in match[1:]]
    for _ in range(n*n):
        pair=next(((i,j) for i in range(n) for j in range(i)
                   if intersects(slots[i],points[order[i]],slots[j],points[order[j]])),None)
        if pair is None: break
        i,j=pair
        order[i],order[j]=order[j],order[i]
    assert pair is None
    return list(zip(order,slots))

located=set()
def plate(i,ids):
    n=17+i
    prefix=f'{i+1:02d}'
    page(n,prefix+'   /   '+modules[i]['nameZh'], '07   /   MODULE  EXPLOSION')
    tx(W-M,525,f'{len(ids)} 个部件    /    点击编号或名称查看分件图',9.7,'CN',gray,'right')
    path=R/'modules'/prefix
    projected=json.loads(path.with_suffix('.json').read_text())
    assert sorted(projected)==sorted(ids)
    w=558
    x=(W-w)/2
    h=w*.75
    y=73
    picture(path.with_suffix('.png'),x,y,w,h)
    points={k:(x+u*w,y+v*h) for k,(u,v,area,r) in projected.items() if area>0 and r>0}
    assert len(points)==len(ids)
    lines=routes(points,positions(points))
    for stroke,width in ((white,1.9),(teal,.7)):
        for k,(lx,ly) in lines:
            line(*points[k],lx,ly,stroke,width)
            line(lx,ly,lx+(-6 if lx<W/2 else 6),ly,stroke,width)
    for k,(lx,ly) in lines:
        assert k not in located
        located.add(k)
        left=lx<W/2
        a=M if left else W-M
        align='left' if left else 'right'
        px,py=points[k]
        C.setFillColor(color(teal));C.setStrokeColor(color(white));C.setLineWidth(.86)
        C.circle(px,py,1.95,stroke=1,fill=1)
        tx(a,ly+3,k,10.5,'MB',teal,align)
        text={'08-004':'耳机与遥控接口','08-006':'Wi-Fi 与蓝牙天线','05-006':'SD 卡',
              '03-009':'DX 传感器封装','01-008':'肩带环加强件'}.get(k,parts[k]['nameZh'])
        tx(a,ly-11,text,9.5,'CN',ink,align,maxw=89)
        link(leaf[k],min(a,lx),ly-16,max(a,lx),ly+17)
    tx(M,49,'交互版    /    “查看结构”选择总成 '+prefix+'，点“一键爆炸”后打开“部件标注”。',9.1,'CN',gray)
    tx(W-M,49,'分件索引    /    '+str(start[prefix]).zfill(2),9.3,'CN',teal,'right')
    link(start[prefix],W-M-102,42,W-M,64)
    C.showPage()

def appendix():
    page(end,'使用方法与精度范围','08   /   REFERENCES')
    text=[
     (0, '01   /   第一件可以从传感器开始',[
        '搜索 03-009，点“查看第 37 步”，对照 Blender 第 1093 帧。',
        '点“单件练习”回到第 1081 帧的装配关系，拖动蓝色轴线，',
        '观察传感器与载板如何分开。点“撤销移动”退回练习起点。',
        '进入练习会重新布置零件并清空当前自由拆解的撤销记录。']),
     (1, '02   /   图中哪些尺寸有依据',[
        '机身标称尺寸约为 127 × 96.8 × 66.5 mm，DX 有效感光面为',
        '23.5 × 15.7 mm。Z 卡口以 55 mm 内径与 16 mm 法兰距为',
        '建模基准。EN-EL25a 采用 34 × 50.5 × 18 mm 标称外形。',
        '不同附件、突出部与测量口径会影响整体包围盒。']),
     (0,'03   /   在 Blender 中查找零件',[
        '在大纲视图里用编号搜索对象，完整前缀为 Z50II-。切换到',
        '第 1 帧查看装配关系。按小键盘 0 进入或离开摄影机视图，',
        '按空格播放动画，按 F12 渲染当前帧。材质贴图和环境光',
        '已嵌入文件。机身保留镜头接口，本版未制作镜头。']),
     (1,'04   /   资料无法确认的部分',[
        '外形参考公开照片和说明书。没有可逐件核实内部布局的',
        '完整公开实拆测绘。主板走线、传动、紧固件、材料和装配',
        '间隙为推定。100 个编号对应交互选择组，包含组合件。',
        '拆解顺序、行程、动画时间仅供教学，请勿用于维修或生产。'])]
    for a,(side,h,lines) in enumerate(text):
        x=M+400*side
        y=478-(a//2)*118
        line(x,y+17,x+380,y+17)
        tx(x,y,h,11,'B',teal)
        for j,l in enumerate(lines):tx(x,y-23-16*j,l,10,'CN',ink,maxw=372)
    tx(M,238,'公开依据',13,'B')
    tx(W-M,238,'点击条目查看原文，访问外部网站时需要联网。',9,'CN',gray,'right')
    refs=[
     ('Nikon','Z50II 机身部件与接口','onlinemanual.nikonimglib.com/z50II/en/02-01.html'),
     ('Nikon','翻转屏的使用姿态','onlinemanual.nikonimglib.com/z50II/en/02-02.html'),
     ('Nikon','机身、传感器和电池规格','onlinemanual.nikonimglib.com/z50II/en/15-08.html'),
     ('Nikon','Z 卡口尺寸与法兰距','www.nikon.com/content/nikoncom/company/global/en/news/2018/0823_nikkor-z_01.html'),
     ('Nikon USA','产品外观与控制件照片','www.nikonusa.com/p/z50ii/1784/overview'),
     ('SD Association','SD 卡与 UHS-II 接点','www.sdcard.org/developers/sd-standard-overview/'),
    ]
    for i,(who,s,url) in enumerate(refs):
        y=205-i*25
        line(M,y+15,W-M,y+15)
        tx(M,y,who,9.5,'AB')
        tx(M+92,y,s,9.4,'CN')
        tx(M+272,y,url,9,'M',teal,maxw=W-M*2-273)
        C.linkURL('https://'+url,(M,y-5,W-M,y+14),relative=0,thickness=0)
    C.showPage()

cover()
overview()
elevations()
studies()
timeline()
for n,(i,j,ids) in enumerate(contents,7):
    catalog(n,i,j,ids)
for i,ids in enumerate(groups):
    plate(i,ids)
appendix()
assert len(used)==100 and located==used
C.save()
print(f'Written {end} pages, {len(used)} indexed parts, {OUT.stat().st_size:,} bytes')
