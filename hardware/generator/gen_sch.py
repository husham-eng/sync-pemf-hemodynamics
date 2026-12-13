import uuid, math, sys, copy, os
from sexp import Q, dump, find, find1
from symlib import flat, pins as libpins, units as libunits
from design import COMPONENTS, GROUP_TITLES, POWER_FLAG_NETS, ESP_PINS
OUT=sys.argv[1]; PROJ='empulse_controller'
G=2.54
def U(): return Q(str(uuid.uuid4()))
def snap(v): return round(v/G)*G
ROOT=U()

def esp32_symbol():
    s=[ 'symbol', Q('EMPULSE:ESP32-DevKitC-V4'), ['pin_names',['offset',1.016]], ['in_bom','yes'], ['on_board','yes'],
        ['property',Q('Reference'),Q('U'),['at',0,26.67,0],['effects',['font',['size',1.27,1.27]]]],
        ['property',Q('Value'),Q('ESP32-DevKitC-V4'),['at',0,-26.67,0],['effects',['font',['size',1.27,1.27]]]],
        ['property',Q('Footprint'),Q('EMPULSE:ESP32-DevKitC-V4_Socket'),['at',0,0,0],['effects',['font',['size',1.27,1.27]],'hide']],
        ['property',Q('Datasheet'),Q('https://docs.espressif.com/projects/esp-idf/en/stable/esp32/hw-reference/esp32/get-started-devkitc.html'),['at',0,0,0],['effects',['font',['size',1.27,1.27]],'hide']],
        ['symbol',Q('ESP32-DevKitC-V4_0_1'),['rectangle',['start',-10.16,24.13],['end',10.16,-24.13],['stroke',['width',0.254],['type','default']],['fill',['type','background']]],
            ['text',Q('USB'),['at',0,-22.86,0],['effects',['font',['size',1.27,1.27]]]]],
        ['symbol',Q('ESP32-DevKitC-V4_1_1')]]
    body=s[-1]
    for pin,name,typ,net in ESP_PINS:
        if pin<=19: x,y,a=-15.24,22.86-(pin-1)*G,0
        else: x,y,a=15.24,22.86-(pin-20)*G,180
        body.append(['pin',typ,'line',['at',x,y,a],['length',5.08],['name',Q(name),['effects',['font',['size',1.016,1.016]]]],['number',Q(str(pin)),['effects',['font',['size',1.016,1.016]]]]])
    return s

def lib_symbol(lib,sym):
    if lib=='EMPULSE': return esp32_symbol()
    s=flat(lib,sym); s[1]=Q(lib+':'+sym); return s

def gfx_bounds(symnode, unit):
    xs=[];ys=[]
    for sub in find(symnode,'symbol'):
        u=int(sub[1].rsplit('_',2)[1]); st=int(sub[1].rsplit('_',2)[2])
        if u not in (0,unit) or st>1: continue
        def walk(n):
            if isinstance(n,list) and n:
                if n[0] in ('start','end','xy','center','mid') and len(n)>=3:
                    try: xs.append(float(n[1])); ys.append(-float(n[2]))
                    except: pass
                if n[0]=='circle':
                    c=find1(n,'center'); r=find1(n,'radius')
                    if c and r:
                        cx,cy,rr=float(c[1]),-float(c[2]),float(r[1]); xs.extend([cx-rr,cx+rr]); ys.extend([cy-rr,cy+rr])
                if n[0]=='pin': return
                for e in n: walk(e)
        for e in sub:
            if isinstance(e,list) and e and e[0]!='pin': walk(e)
    return xs,ys

items=[]   # placed objects
libsyms={}
def add_lib(lib,sym):
    k=lib+':'+sym
    if k not in libsyms: libsyms[k]=lib_symbol(lib,sym)
    return libsyms[k]

# Build placement records
recs=[]
flag_i=1
comps=list(COMPONENTS)
for net in POWER_FLAG_NETS:
    comps.append(dict(ref='#FLG%02d'%flag_i,lib='power',sym='PWR_FLAG',value='PWR_FLAG',fp='',pins={'1':net},group='POWER',desc='')); flag_i+=1
for c in comps:
    s=add_lib(c['lib'],c['sym'])
    allp=libpins(s)
    for u in libunits(s):
        ps=[p for p in allp if p['unit'] in (0,u)]
        if c['lib']=='power': ps=allp
        geo=[]
        xs,ys=gfx_bounds(s,u)
        for p in ps:
            net=c['pins'].get(p['num'],'__NC__')
            px,py=p['x'],-p['y']
            a=math.radians(p['ang']); dx,dy=-math.cos(a), math.sin(a)   # stub direction in schematic coords
            dx,dy=round(dx),round(dy)
            geo.append((p,net,px,py,dx,dy))
            xs.append(px); ys.append(py)
            if net and net!='__NC__':
                L=len(net)*1.05+1.5
                ex,ey=px+dx*G, py+dy*G
                xs.append(ex+dx*L); ys.append(ey+dy*L)
                if dx==0: xs.extend([ex-1.5,ex+1.5])
                else: ys.extend([ey-1.5,ey+1.5])
        if not xs: xs=[-2,2]; ys=[-2,2]
        recs.append(dict(c=c,unit=u,geo=geo,bb=(min(xs)-1,min(ys)-4,max(xs)+1,max(ys)+4)))

# group packing
order=['MCU','POWER','DRIVE','COIL','PUMP','SENSE','SYNC','MECH']
blocks=[]
MAXW={'MCU':120,'POWER':260,'DRIVE':260,'COIL':200,'PUMP':200,'SENSE':260,'SYNC':260,'MECH':120}
for g in order:
    rs=[r for r in recs if r['c']['group']==g]
    x=0;y=12;rowh=0;w=0;pl=[]
    for r in rs:
        bw=r['bb'][2]-r['bb'][0]+6; bh=r['bb'][3]-r['bb'][1]+4
        if x>0 and x+bw>MAXW[g]: x=0; y+=rowh; rowh=0
        pl.append((r,x,y)); x+=bw; rowh=max(rowh,bh); w=max(w,x)
    blocks.append(dict(g=g,pl=pl,w=w+4,h=y+rowh+4))
# place blocks in 2 columns
cols=[[],[]]; colh=[0,0]
for b in blocks:
    i=0 if colh[0]<=colh[1] else 1
    cols[i].append(b); colh[i]+=b['h']+10
colx=[15, 15+max(b['w'] for b in cols[0])+15]
sch=[]
for ci,col in enumerate(cols):
    y0=15
    for b in col:
        bx,by=colx[ci],y0
        sch.append(['rectangle',['start',bx-3,by-3],['end',bx+b['w'],by+b['h']],['stroke',['width',0.3],['type','dash']],['fill',['type','none']],['uuid',U()]])
        sch.append(['text',Q(GROUP_TITLES[b['g']]),['at',bx,by+3,0],['effects',['font',['size',2.54,2.54],'bold'],['justify','left','bottom']],['uuid',U()]])
        for r,x,y in b['pl']:
            ox=snap(bx+x-r['bb'][0]); oy=snap(by+y-r['bb'][1])
            r['org']=(ox,oy)
        y0+=b['h']+10
pw=colx[1]+max(b['w'] for b in cols[1])+15; ph=max(colh)+30
paper='A2' if pw<=594 and ph<=420 else 'A1'
print('page',pw,ph,paper)

for r in recs:
    c=r['c']; ox,oy=r['org']; u=r['unit']
    bb=r['bb']
    ref=c['ref']
    inst=['symbol',['lib_id',Q(c['lib']+':'+c['sym'])],['at',ox,oy,0],['unit',u],['in_bom','no' if ref.startswith('#') else 'yes'],['on_board','no' if ref.startswith('#') else 'yes'],['dnp','no'],['uuid',U()],
          ['property',Q('Reference'),Q(ref),['at',ox+(bb[0]+bb[2])/2,oy+bb[1]+2.5,0],['effects',['font',['size',1.27,1.27]]] + (['hide'] if ref.startswith('#') else [])],
          ['property',Q('Value'),Q(c['value']),['at',ox+(bb[0]+bb[2])/2,oy+bb[3]-1.5,0],['effects',['font',['size',1.27,1.27]]] + (['hide'] if ref.startswith('#') else [])],
          ['property',Q('Footprint'),Q(c['fp']),['at',ox,oy,0],['effects',['font',['size',1.27,1.27]],'hide']],
          ['property',Q('Datasheet'),Q(''),['at',ox,oy,0],['effects',['font',['size',1.27,1.27]],'hide']]]
    if c.get('desc'): inst.append(['property',Q('Description'),Q(c['desc']),['at',ox,oy,0],['effects',['font',['size',1.27,1.27]],'hide']])
    for p,net,px,py,dx,dy in r['geo']:
        inst.append(['pin',Q(p['num']),['uuid',U()]])
    inst.append(['instances',['project',Q(PROJ),['path',Q('/'+ROOT),['reference',Q(ref)],['unit',u]]]])
    sch.append(inst)
    for p,net,px,py,dx,dy in r['geo']:
        x1,y1=ox+px,oy+py
        if net is None or net=='__NC__':
            sch.append(['no_connect',['at',x1,y1],['uuid',U()]]); continue
        x2,y2=x1+dx*G,y1+dy*G
        sch.append(['wire',['pts',['xy',x1,y1],['xy',x2,y2]],['stroke',['width',0],['type','default']],['uuid',U()]])
        ang={(1,0):0,(-1,0):180,(0,-1):90,(0,1):270}[(dx,dy)]
        just='left' if ang in (0,90) else 'right'
        sch.append(['label',Q(net),['at',x2,y2,ang],['fields_autoplaced'],['effects',['font',['size',1.27,1.27]],['justify',just,'bottom']],['uuid',U()]])

notes=["Labels with the same name are connected. #FLG = power flags (ERC only).",
       "Coil current up to 4 A: use 2 mm tracks / 10 A terminal blocks. Relay K1 must only switch with the coil drive OFF (firmware enforces).",
       "Bench / ex-vivo research prototype. Not a medical device; not for use on people."]
for i,t in enumerate(notes):
    sch.append(['text',Q(t),['at',15,ph-15+i*4,0],['effects',['font',['size',1.8,1.8]],['justify','left','bottom']],['uuid',U()]])

doc=['kicad_sch',['version',20230121],['generator','eeschema'],['uuid',ROOT],['paper',Q(paper)],
     ['title_block',['title',Q('EMPULSE controller - cardiac-sync PEMF bench')],['date',Q('2026-12-10')],['rev',Q('1.0')],
      ['company',Q('Husham Saied - PSMCHS BMT')],['comment',1,Q('Research prototype for in-vitro / ex-vivo use only')]],
     ['lib_symbols']+list(libsyms.values())]+sch+[['sheet_instances',['path',Q('/'),['page',Q('1')]]]]
open(OUT,'w').write(dump(doc)+'\n')
# also write custom symbol lib
open(os.path.join(os.path.dirname(OUT),'empulse.kicad_sym'),'w').write(dump(['kicad_symbol_lib',['version',20220914],['generator','kicad_symbol_editor'],
     ['symbol',Q('ESP32-DevKitC-V4')]+esp32_symbol()[2:]])+'\n')
