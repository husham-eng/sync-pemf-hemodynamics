"""Small grid A* autorouter for the 2-layer THT carrier board (pcbnew python, KiCad 7)."""
import pcbnew, numpy as np, heapq, sys, math, time
from scipy.ndimage import binary_dilation, distance_transform_edt
PCB=sys.argv[1]; OUTP=sys.argv[2] if len(sys.argv)>2 else PCB
G=0.25
HI={'COIL_P','COIL_N','COIL_A2','COIL_B1','COIL_B2','+24V','+24V_F','+24V_SW','VIN_24','PUMP_N'}
PW={'GND','+5V','+3V3'}
def cls(name):
    if name in HI: return (1.8,0.3)
    if name in PW: return (0.8,0.25)
    return (0.3,0.25)
VIA_D,VIA_DR=0.8,0.4
b=pcbnew.LoadBoard(PCB)
for t in list(b.GetTracks()): b.Remove(t)
bb=b.GetBoardEdgesBoundingBox()
X0,Y0=pcbnew.ToMM(bb.GetX()),pcbnew.ToMM(bb.GetY()); BW,BH=pcbnew.ToMM(bb.GetWidth()),pcbnew.ToMM(bb.GetHeight())
NX,NY=int(BW/G)+1,int(BH/G)+1
LAYERS=[pcbnew.F_Cu,pcbnew.B_Cu]
owner=np.full((2,NY,NX),-1,np.int32)   # copper raster: netcode, -2 = no-net metal
def c2mm(ix,iy): return X0+ix*G, Y0+iy*G
def disk(r):
    n=int(math.ceil(r/G)); y,x=np.mgrid[-n:n+1,-n:n+1]; return (x*x+y*y)*G*G<=r*r+1e-9
pad_cells={}  # pad -> list of (l,y,x)
for fp in b.GetFootprints():
    for p in fp.Pads():
        pb=p.GetBoundingBox(); x1,y1=pcbnew.ToMM(pb.GetX())-X0,pcbnew.ToMM(pb.GetY())-Y0
        x2,y2=x1+pcbnew.ToMM(pb.GetWidth()),y1+pcbnew.ToMM(pb.GetHeight())
        cells=[]
        for iy in range(max(0,int(y1/G)),min(NY,int(y2/G)+2)):
            for ix in range(max(0,int(x1/G)),min(NX,int(x2/G)+2)):
                x,y=c2mm(ix,iy)
                if p.HitTest(pcbnew.VECTOR2I_MM(x,y)):
                    for li,L in enumerate(LAYERS):
                        if p.IsOnLayer(L): cells.append((li,iy,ix))
        if not cells:   # tiny pad: take centre
            pc=p.GetPosition(); ix,iy=int(round((pcbnew.ToMM(pc.x)-X0)/G)),int(round((pcbnew.ToMM(pc.y)-Y0)/G))
            cells=[(li,iy,ix) for li,L in enumerate(LAYERS) if p.IsOnLayer(L)]
        nc=p.GetNetCode()
        for c in cells: owner[c]= nc if nc>0 else -2
        pad_cells[p]=cells
edge=np.zeros((NY,NX),bool); edge[0,:]=edge[-1,:]=edge[:,0]=edge[:,-1]=True
DIRS=[(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
def route_conn(net,hw,clr,src_cells,tree):
    blocked=[]; vblock=None
    for li in range(2):
        other=(owner[li]!=-1)&(owner[li]!=net)
        blk=binary_dilation(other,disk(hw+clr+1.0*G)) | binary_dilation(edge,disk(hw+0.4))
        blocked.append(blk)
    vb=[binary_dilation((owner[li]!=-1)&(owner[li]!=net),disk(VIA_D/2+clr+1.0*G)) for li in range(2)]
    vblock=vb[0]|vb[1]|binary_dilation(edge,disk(VIA_D/2+0.4))
    dist=distance_transform_edt(~(tree[0]|tree[1]))
    srcset=set(src_cells)
    openh=[]; best={}
    for (l,y,x) in src_cells:
        for d in range(8):
            s=(l,y,x,d); best[s]=0; heapq.heappush(openh,(dist[y,x]*1.0,0.0,s,None))
    par={}
    n=0
    while openh:
        f,g,s,pr=heapq.heappop(openh)
        if best.get(s,1e18)<g: continue
        if s in par: continue
        par[s]=pr
        l,y,x,d=s
        if tree[l][y,x] and (l,y,x) not in srcset:
            path=[]; cur=s
            while cur is not None: path.append(cur[:3]); cur=par[cur]
            return path[::-1]
        n+=1
        if n>400000: return None
        for nd,(dx,dy) in enumerate(DIRS):
            nx_,ny_=x+dx,y+dy
            if not(0<=nx_<NX and 0<=ny_<NY): continue
            if blocked[l][ny_,nx_] and not tree[l][ny_,nx_] and (l,ny_,nx_) not in srcset: continue
            step=1.414 if dx and dy else 1.0
            pen=1.0
            if l==0 and dy!=0 and dx==0: pen=1.25
            if l==1 and dx!=0 and dy==0: pen=1.25
            turn=0 if nd==d else 0.6
            ng=g+step*pen+turn
            ns=(l,ny_,nx_,nd)
            if ng<best.get(ns,1e18):
                best[ns]=ng; heapq.heappush(openh,(ng+dist[ny_,nx_]*1.0,ng,ns,s))
        # via
        if not vblock[y,x]:
            ns=(1-l,y,x,d); ng=g+25
            if ng<best.get(ns,1e18):
                best[ns]=ng; heapq.heappush(openh,(ng+dist[y,x],ng,ns,s))
    return None
def paint(net,hw,l,p1,p2,tree):
    (y1,x1),(y2,x2)=p1,p2
    r=int(math.ceil(hw/G))+1
    ys=slice(max(0,min(y1,y2)-r),min(NY,max(y1,y2)+r+1)); xs=slice(max(0,min(x1,x2)-r),min(NX,max(x1,x2)+r+1))
    yy,xx=np.mgrid[ys,xs]
    vx,vy=x2-x1,y2-y1; L2=vx*vx+vy*vy
    t=np.clip(((xx-x1)*vx+(yy-y1)*vy)/L2,0,1) if L2>0 else 0
    d2=((xx-x1-t*vx)**2+(yy-y1-t*vy)**2)*G*G
    m=d2<=hw*hw+1e-9
    sub=owner[l][ys,xs]; sub[m&(sub==-1)]=net
    # centreline into tree
    steps=max(abs(x2-x1),abs(y2-y1))
    for k in range(steps+1):
        tree[l][y1+round(k*(y2-y1)/max(steps,1)), x1+round(k*(x2-x1)/max(steps,1))]=True
def emit(netinfo,hw,path,tree,net):
    # split into runs, simplify, create tracks / vias
    segs=[]; vias=[]
    run=[path[0]]
    for a,bq in zip(path,path[1:]):
        if bq[0]!=a[0]: vias.append(a[1:]); segs.append(run); run=[bq]
        else: run.append(bq)
    segs.append(run)
    for run in segs:
        l=run[0][0]; pts=[(p[1],p[2]) for p in run]
        simp=[pts[0]]
        for i in range(1,len(pts)-1):
            d1=(pts[i][0]-simp[-1][0],pts[i][1]-simp[-1][1]); d2=(pts[i+1][0]-pts[i][0],pts[i+1][1]-pts[i][1])
            if d1[0]*d2[1]-d1[1]*d2[0]!=0: simp.append(pts[i])
        if len(pts)>1: simp.append(pts[-1])
        for p1,p2 in zip(simp,simp[1:]):
            tr=pcbnew.PCB_TRACK(b); x1,y1=c2mm(p1[1],p1[0]); x2,y2=c2mm(p2[1],p2[0])
            tr.SetStart(pcbnew.VECTOR2I_MM(x1,y1)); tr.SetEnd(pcbnew.VECTOR2I_MM(x2,y2)); tr.SetWidth(pcbnew.FromMM(2*hw))
            tr.SetLayer(LAYERS[l]); tr.SetNet(netinfo); b.Add(tr); paint(net,hw,l,p1,p2,tree)
    for (y,x) in vias:
        v=pcbnew.PCB_VIA(b); xm,ym=c2mm(x,y); v.SetPosition(pcbnew.VECTOR2I_MM(xm,ym)); v.SetWidth(pcbnew.FromMM(VIA_D)); v.SetDrill(pcbnew.FromMM(VIA_DR))
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu); v.SetNet(netinfo); b.Add(v)
        for li in range(2): paint(net,VIA_D/2,li,(y,x),(y,x),tree)
# nets
netpads={}
for p in pad_cells:
    if p.GetNetCode()>0: netpads.setdefault(p.GetNetCode(),[]).append(p)
names={nc:b.FindNet(nc).GetNetname() if False else None for nc in netpads}
ninfo={}
for nc in netpads:
    ni=netpads[nc][0].GetNet(); ninfo[nc]=ni; names[nc]=ni.GetNetname()
def span(nc):
    ps=[p.GetPosition() for p in netpads[nc]]; xs=[q.x for q in ps]; ys=[q.y for q in ps]
    return (max(xs)-min(xs))+(max(ys)-min(ys))
PRI=[x for x in (sys.argv[3].split('|') if len(sys.argv)>3 else []) if x]
order=sorted([nc for nc in netpads if len(netpads[nc])>1], key=lambda nc:(-100+PRI.index(names[nc]) if names[nc] in PRI else 0 if names[nc] in HI else 1 if names[nc] in ('+5V','+3V3') else 3 if names[nc]=='GND' else 2, span(nc)))
fails=[]; t0=time.time()
for nc in order:
    name=names[nc]; hw0,clr=cls(name); hw0/=2
    pads=netpads[nc]
    cx=np.mean([pcbnew.ToMM(p.GetPosition().x) for p in pads]); cy=np.mean([pcbnew.ToMM(p.GetPosition().y) for p in pads])
    pads=sorted(pads,key=lambda p:(pcbnew.ToMM(p.GetPosition().x)-cx)**2+(pcbnew.ToMM(p.GetPosition().y)-cy)**2)
    tree=np.zeros((2,NY,NX),bool)
    for c in pad_cells[pads[0]]: tree[c]=True
    remaining=pads[1:]
    while remaining:
        # nearest remaining pad to tree
        tp=np.argwhere(tree[0]|tree[1])
        def dd(p):
            px=(pcbnew.ToMM(p.GetPosition().x)-X0)/G; py=(pcbnew.ToMM(p.GetPosition().y)-Y0)/G
            return np.min((tp[:,0]-py)**2+(tp[:,1]-px)**2)
        remaining.sort(key=dd); p=remaining.pop(0)
        path=None
        for hw in ([hw0, hw0*0.7] if name in HI or name in PW else [hw0]):
            path=route_conn(nc,hw,clr,pad_cells[p],tree)
            if path: emit(ninfo[nc],hw,path,tree,nc); break
        if path is None:
            fails.append((name,p.GetParent().GetReference()+'.'+p.GetNumber()))
        for c in pad_cells[p]: tree[c]=True
    print(f'{name:12s} pads={len(netpads[nc]):2d}  t={time.time()-t0:6.1f}s', flush=True)
print('FAILED:',fails)
print('FAILNETS:'+'|'.join(sorted({f[0] for f in fails})))
b.Save(OUTP)
